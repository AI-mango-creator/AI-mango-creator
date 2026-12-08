"""P0 唯一模型出口；视觉与文本分别调用，不在导入时读取密钥。"""

import base64
import json
import os
import shlex
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter, sleep
from uuid import uuid4

import httpx2
from pydantic import BaseModel, ValidationError

from app.llm.errors import LLMError, classify_response_error
from app.models import ErrorCategory, ProviderCompletion

ROOT = Path(__file__).resolve().parents[2]
ENV_PATH = ROOT / ".env"
LOG_PATH = Path(os.getenv("APP_DATA_DIR", ROOT / "data")) / "llm.log"
_http_client = httpx2.Client


@dataclass
class _Request:
    case_id: str
    prompt_version: str
    attempts: int = 0
    rate_retries: int = 0


_request: ContextVar[_Request | None] = ContextVar("llm_request", default=None)


@contextmanager
def request_context(*, case_id: str, prompt_version: str):
    """网络重试和 S3 重生成共享每次生成最多三次的预算。"""
    token = _request.set(_Request(case_id, prompt_version))
    try:
        yield _request.get()
    finally:
        _request.reset(token)


def _configuration() -> tuple[str, str, str]:
    names = ("DASHSCOPE_API_KEY", "DASHSCOPE_BASE_URL", "DASHSCOPE_MODEL")
    values = {}
    try:
        # systemd loads its private EnvironmentFile before dropping to the service user.
        # A complete process environment must not depend on reopening that root-owned file.
        needs_file = any(name not in os.environ for name in names)
        lines = ENV_PATH.read_text(encoding="utf-8").splitlines() if needs_file and ENV_PATH.exists() else []
        for line in lines:
            tokens = shlex.split(line, comments=True)
            if tokens and tokens[0] == "export":
                tokens = tokens[1:]
            if len(tokens) == 1 and "=" in tokens[0]:
                name, value = tokens[0].split("=", 1)
                values[name] = value
    except (OSError, ValueError):
        raise LLMError("MODEL_CONFIG", "无法读取 .env，请检查文件权限与引号。") from None
    result = tuple(os.environ.get(name, values.get(name, "")).strip() for name in names)
    for name, value in zip(names, result):
        if not value or value.startswith(("your-", "<")):
            raise LLMError("MODEL_CONFIG", f"请先在 .env 配置 {name}，再调用模型。")
    try:
        url = httpx2.URL(result[1])
    except httpx2.InvalidURL:
        raise LLMError("MODEL_CONFIG", "DASHSCOPE_BASE_URL 地址格式无效。") from None
    if url.scheme != "https" or not url.host or url.userinfo or url.query or url.fragment:
        raise LLMError("MODEL_CONFIG", "DASHSCOPE_BASE_URL 必须是无凭据、无查询参数的 HTTPS 地址。")
    return result


def _write_log(record):
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        raise LLMError("MODEL_CONFIG", "模型调用日志无法写入，请检查 data 目录权限。") from None


def _log(context, started, usage, outcome, failure=None):
    record = {
        "case_id": context.case_id, "prompt_version": context.prompt_version,
        "latency_ms": round((perf_counter() - started) * 1000),
        "prompt_tokens": usage.prompt_tokens if usage else None,
        "completion_tokens": usage.completion_tokens if usage else None,
        "degraded": False, "outcome": outcome, "event": "model_call",
        "category": failure.category.value if failure else None,
        "http_status": failure.http_status if failure else None,
        "provider_code": failure.provider_code if failure else None,
        "diagnostic": failure.diagnostic if failure else None,
    }
    _write_log(record)


def log_degradation(*, case_id, prompt_version, latency_ms, reason):
    _write_log({
        "event": "fallback", "case_id": case_id, "prompt_version": prompt_version,
        "latency_ms": latency_ms, "prompt_tokens": None, "completion_tokens": None,
        "degraded": True, "degrade_reason": reason,
    })


def chat(messages, *, schema: type[BaseModel], timeout=20, max_retries=2, wait=sleep, retry_delay=5) -> str:
    """返回经协议校验的内容文本；业务内容由 S3 使用同一 schema 解析。"""
    context = _request.get()
    if context is None:
        with request_context(case_id=str(uuid4()), prompt_version="outfit_compose.v1"):
            return chat(messages, schema=schema, timeout=timeout, max_retries=max_retries,
                        wait=wait, retry_delay=retry_delay)
    key, base_url, model = _configuration()
    if not 0 < timeout <= 20 or not 0 <= max_retries <= 2:
        raise LLMError("MODEL_CONFIG", "模型超时必须在 0–20 秒内，重试次数必须在 0–2 内。")
    if retry_delay < 0:
        raise LLMError("MODEL_CONFIG", "限流等待时间不能为负数。")
    pending = [dict(message) for message in messages]
    for retry in range(max_retries + 1):
        if context.attempts >= 3:
            raise LLMError("MODEL_NETWORK", "本次编排已用完三次模型调用预算。")
        context.attempts += 1
        started, usage, outcome = perf_counter(), None, "MODEL_NETWORK"
        failure = None
        try:
            with _http_client(timeout=timeout, follow_redirects=False) as transport:
                response = transport.post(
                    base_url.rstrip("/") + "/chat/completions",
                    headers={"Authorization": f"Bearer {key}"},
                    json={
                        "model": model, "messages": pending, "temperature": 0.3,
                        "max_tokens": 2048, "enable_thinking": False,
                        "response_format": {"type": "json_schema", "json_schema": {
                            "name": schema.__name__, "strict": True,
                            "schema": schema.model_json_schema(),
                        }},
                    },
                )
            if response.status_code != 200:
                failure = classify_response_error(response.status_code, response.text)
                outcome = failure.category.value
                if failure.category == ErrorCategory.RATE_LIMIT:
                    if context.rate_retries >= 1:
                        raise failure
                elif response.status_code < 500:
                    raise failure
            else:
                envelope = ProviderCompletion.model_validate_json(response.text)
                usage = envelope.usage
                if envelope.choices[0].finish_reason not in (None, "stop"):
                    outcome = "MODEL_RESPONSE"
                    failure = LLMError(outcome, "模型输出未完整结束，请重新生成。")
                    raise failure
                outcome = "ok"
                return envelope.choices[0].message.content
        except httpx2.TimeoutException:
            outcome = "MODEL_TIMEOUT"
            failure = LLMError(outcome, "模型响应超过时限，请稍后再试。")
            raise failure from None
        except httpx2.RequestError:
            failure = LLMError("MODEL_NETWORK", "无法连接模型服务，请检查网络后重试。")
        except ValidationError:
            outcome = "MODEL_RESPONSE"
            failure = LLMError(outcome, "模型服务响应格式无效。")
            raise failure from None
        finally:
            _log(context, started, usage, outcome, failure)
        if retry == max_retries or context.attempts >= 3:
            raise failure
        if failure.category == ErrorCategory.RATE_LIMIT:
            context.rate_retries += 1
            wait(retry_delay)
        pending.append({"role": "user", "content": f"上次调用失败：{failure} 请基于原始输入重新生成。"})
    raise LLMError("MODEL_NETWORK", "模型服务暂不可用。")


def vision(prompt, image, *, model, prompt_version, case_id, validate,
           timeout=20, max_retries=2, wait=sleep, retry_delay=5, mime_type="image/jpeg"):
    """视觉唯一出口；保留失败原文，结构错误带原因重试，超时/未授权立即停止。"""
    key, base_url, _ = _configuration()
    if not 0 < timeout <= 20 or not 0 <= max_retries <= 2 or retry_delay < 0:
        raise LLMError("MODEL_CONFIG", "视觉调用必须满足20秒、最多重试2次且等待非负。")
    if mime_type not in ("image/jpeg", "image/png", "image/webp"):
        raise LLMError("MODEL_CONFIG", "视觉调用只支持JPG、PNG或WebP照片。")
    image_data = base64.b64encode(Path(image).read_bytes()).decode("ascii")
    pending = [{"role": "user", "content": [
        {"type": "text", "text": prompt},
        {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64," + image_data}},
    ]}]
    attempts, total_started = [], perf_counter()
    with request_context(case_id=case_id, prompt_version=prompt_version):
        context = _request.get()
        for retry in range(max_retries + 1):
            context.attempts += 1
            started, usage, failure = perf_counter(), None, None
            raw, status = None, None
            try:
                with _http_client(timeout=timeout, follow_redirects=False) as transport:
                    response = transport.post(
                        base_url.rstrip("/") + "/chat/completions",
                        headers={"Authorization": f"Bearer {key}"},
                        json={"model": model, "messages": pending, "temperature": 0,
                              "max_tokens": 600, "enable_thinking": False},
                    )
                status = response.status_code
                if status != 200:
                    failure = classify_response_error(status, response.text)
                else:
                    envelope = ProviderCompletion.model_validate_json(response.text)
                    usage = envelope.usage
                    raw = envelope.choices[0].message.content
                    if envelope.choices[0].finish_reason not in (None, "stop"):
                        raise ValueError("响应未完整结束")
                    validate(raw)
            except httpx2.TimeoutException:
                failure = LLMError("MODEL_TIMEOUT", "识别响应超时，本张照片不再重试。")
            except httpx2.RequestError:
                failure = LLMError("MODEL_NETWORK", "无法连接识别服务，请检查网络。")
            except (ValidationError, ValueError):
                failure = LLMError("MODEL_RESPONSE", "识别输出未通过JSON/单品字段校验，请返回完整且合法的字段。")
            finally:
                _log(context, started, usage, failure.category.value if failure else "ok", failure)
            attempt = {"http_status": status, "raw_content": raw.replace(key, "[REDACTED]") if raw else raw,
                       "latency_ms": round((perf_counter() - started) * 1000),
                       "error": str(failure) if failure else None,
                       "category": failure.category.value if failure else None}
            attempts.append(attempt)
            if failure is None or failure.category in (ErrorCategory.AUTH, ErrorCategory.TIMEOUT):
                break
            if retry == max_retries:
                break
            if failure.category == ErrorCategory.RATE_LIMIT:
                if context.rate_retries >= 1:
                    break
                context.rate_retries += 1
                wait(retry_delay)
            pending.append({"role": "user", "content": f"上次识别失败：{failure} 请按原始要求重新识别。"})
    return {**attempts[-1], "attempts": attempts, "latency_ms": round((perf_counter() - total_started) * 1000)}


# T21 native image API. Existing chat/vision and their log format are unchanged.
_tryon_http_client = httpx2.Client
_aliyun_http_client = httpx2.AsyncClient


def tryon_configuration(provider=None):
    values = {}
    try:
        for line in ENV_PATH.read_text().splitlines() if ENV_PATH.exists() else []:
            tokens = shlex.split(line, comments=True)
            if tokens and tokens[0] == 'export':
                tokens = tokens[1:]
            if len(tokens) == 1 and '=' in tokens[0]:
                name, value = tokens[0].split('=', 1)
                values[name] = value
    except (OSError, ValueError):
        raise LLMError('MODEL_CONFIG', '无法读取试穿配置，请检查.env。') from None
    if (provider or os.environ.get('TRYON_PROVIDER', values.get('TRYON_PROVIDER', 'fashn'))) == 'aliyun':
        return _aliyun_config(values)
    key = os.environ.get('FASHN_API_KEY', values.get('FASHN_API_KEY', '')).strip()
    if not key or key.startswith(('your-', '<')):
        raise LLMError('MODEL_CONFIG', '试穿服务尚未配置，请在后端.env设置FASHN_API_KEY。')
    return key


def _tryon_request(method, suffix, body=None):
    from app.models import ProviderTryon

    key = tryon_configuration('fashn')
    started, outcome = perf_counter(), 'failed'
    try:
        with _tryon_http_client(timeout=20, follow_redirects=False) as transport:
            response = (transport.post('https://api.fashn.ai/v1/'+suffix, headers={'Authorization': 'Bearer '+key}, json=body)
                        if method == 'POST' else transport.get('https://api.fashn.ai/v1/'+suffix, headers={'Authorization': 'Bearer '+key}))
        if response.status_code in (401, 403):
            raise LLMError('MODEL_CONFIG', '试穿服务暂不可用，请检查后端配置。', http_status=response.status_code)
        if response.status_code == 429:
            raise LLMError('MODEL_RATE_LIMIT', '试穿服务正忙，请稍后重新确认试穿。', category=ErrorCategory.RATE_LIMIT, http_status=429)
        if not 200 <= response.status_code < 300:
            raise LLMError('MODEL_NETWORK', '试穿服务暂不可用，请稍后再试。')
        if len(response.content) > 15*1024*1024:
            raise LLMError('MODEL_RESPONSE', '试穿结果过大，暂时无法处理。')
        result = ProviderTryon.model_validate(response.json())
        outcome = 'ok'
        return result
    except httpx2.TimeoutException:
        raise LLMError('MODEL_TIMEOUT', '试穿提交或查询超时，请稍后查看任务。') from None
    except httpx2.HTTPError:
        raise LLMError('MODEL_NETWORK', '试穿连接中断，请稍后查看任务。') from None
    except (ValidationError, ValueError):
        raise LLMError('MODEL_RESPONSE', '试穿响应格式有误，请稍后查看任务。') from None
    finally:
        _write_log({'event': 'tryon_call', 'case_id': _request.get().case_id if _request.get() else str(uuid4()), 'prompt_version': 'fashn.tryon-v1.6',
                    'latency_ms': round((perf_counter()-started)*1000), 'prompt_tokens': None,
                    'completion_tokens': None, 'degraded': False, 'operation': method, 'outcome': outcome})


def tryon_submit(person, garment, category):
    if category not in ('tops', 'bottoms', 'one-pieces'):
        raise LLMError('MODEL_RESPONSE', '此类服饰暂不支持试穿。')
    def uri(data):
        mime = 'image/png' if data.startswith(b'\x89PNG') else 'image/webp' if data.startswith(b'RIFF') else 'image/jpeg'
        return 'data:'+mime+';base64,'+base64.b64encode(data).decode('ascii')
    return _tryon_request('POST', 'run', {'model_name': 'tryon-v1.6', 'inputs': {
        'model_image': uri(person), 'garment_image': uri(garment), 'category': category,
        'num_samples': 1, 'return_base64': True, 'output_format': 'jpeg',
        'mode': 'balanced', 'moderation_level': 'conservative', 'seed': 42}})


def tryon_status(task_id):
    import re
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,200}', task_id):
        raise LLMError('MODEL_RESPONSE', '试穿任务编号无效。')
    return _tryon_request('GET', 'status/'+task_id)


ALIYUN_TRYON_VERSION = 'aliyun.wan2.7-image.tryon-v1'


def _aliyun_config(values):
    from urllib.parse import urlsplit
    key = os.environ.get('DASHSCOPE_API_KEY', values.get('DASHSCOPE_API_KEY', '')).strip()
    base = os.environ.get('TRYON_BASE_URL', values.get('TRYON_BASE_URL', '')).strip()
    if not base:
        base = os.environ.get('DASHSCOPE_BASE_URL', values.get('DASHSCOPE_BASE_URL', ''))
        u = urlsplit(base)
        base = 'https://'+(u.hostname or '')
    u = urlsplit(base)
    import re
    if not key or key.startswith(('your-', '<')) or u.scheme != 'https' or u.username or u.password or u.port or u.query or u.fragment or u.path not in ('', '/') or not (u.hostname == 'dashscope.aliyuncs.com' or re.fullmatch(r'[A-Za-z0-9-]+\.cn-beijing\.maas\.aliyuncs\.com', u.hostname or '')):
        raise LLMError('MODEL_CONFIG', '请配置北京地域百炼密钥和正确的试穿地址。')
    from app.db import PROJECT_ROOT
    budget = os.environ.get('TRYON_BUDGET_DB', values.get('TRYON_BUDGET_DB', str(PROJECT_ROOT/'data/app.db')))
    if not Path(budget).is_absolute():
        raise LLMError('MODEL_CONFIG', '试穿预算库必须配置绝对路径。')
    return {'key': key, 'base': base.rstrip('/'), 'version': ALIYUN_TRYON_VERSION, 'budget_path': str(Path(budget).resolve())}


def aliyun_tryon_preflight(data):
    from app.services.community import _image
    mime, _ = _image(data)
    width = height = 0
    if mime == 'image/png':
        width, height = int.from_bytes(data[16:20], 'big'), int.from_bytes(data[20:24], 'big')
        if data[25] not in (0, 2) or b'tRNS' in data:
            raise LLMError('MODEL_RESPONSE', '试穿请选择不透明PNG或JPG图片。')
    elif mime == 'image/jpeg':
        pos = 2
        while pos+8 < len(data):
            if data[pos] != 255:
                break
            while data[pos] == 255:
                pos += 1
            marker = data[pos];pos += 1
            if marker in (0xD8, 0xD9):
                continue
            size = int.from_bytes(data[pos:pos+2], 'big')
            if marker in (0xC0, 0xC1, 0xC2):
                height, width = int.from_bytes(data[pos+3:pos+5], 'big'), int.from_bytes(data[pos+5:pos+7], 'big')
                break
            if size < 2:
                break
            pos += size
    elif mime == 'image/webp':
        kind, chunk = data[12:16], data[20:]
        if kind == b'VP8X':
            width, height = int.from_bytes(chunk[4:7], 'little')+1, int.from_bytes(chunk[7:10], 'little')+1
        elif kind == b'VP8 ':
            width, height = int.from_bytes(chunk[6:8], 'little') & 16383, int.from_bytes(chunk[8:10], 'little') & 16383
        elif kind == b'VP8L':
            bits = int.from_bytes(chunk[1:5], 'little');width, height = (bits & 16383)+1, ((bits >> 14) & 16383)+1
    if not (240 <= width <= 8000 and 240 <= height <= 8000 and 1/8 <= width/height <= 8):
        raise LLMError('MODEL_RESPONSE', '试穿照片宽高需为240–8000像素，比例在1:8至8:1之间。')
    return 'data:'+mime+';base64,'+base64.b64encode(data).decode('ascii')


def _aliyun_bounded(operation):
    import asyncio

    async def run():
        return await asyncio.wait_for(operation, timeout=20)
    return asyncio.run(run())


def _aliyun_task(method, suffix, config, body=None):
    from app.models import AliyunTaskResponse
    started = perf_counter();outcome = 'failed';request_id = None;image_count = None
    try:
        async def request():
            async with _aliyun_http_client(timeout=20, follow_redirects=False) as transport:
                headers = {'Authorization': 'Bearer '+config['key']}
                if method == 'POST':
                    headers['X-DashScope-Async'] = 'enable'
                    return await transport.post(config['base']+'/api/v1/'+suffix, headers=headers, json=body)
                return await transport.get(config['base']+'/api/v1/'+suffix, headers=headers)
        r = _aliyun_bounded(request())
        if r.status_code in (401,403):
            raise LLMError('MODEL_CONFIG', '阿里云试穿未授权，请检查模型权限、地域或账户余额。', http_status=r.status_code)
        if r.status_code == 429:
            raise LLMError('MODEL_RATE_LIMIT', '阿里云试穿繁忙，请稍后查询原任务。', http_status=429)
        if not 200 <= r.status_code < 300:
            raise LLMError('MODEL_NETWORK', '阿里云试穿服务返回异常，请稍后查询原任务。', http_status=r.status_code)
        if len(r.content) > 1024*1024:
            raise ValueError()
        result = AliyunTaskResponse.model_validate(r.json())
        import re
        request_id = result.request_id if result.request_id and re.fullmatch(r'[A-Za-z0-9-]{1,100}',result.request_id) else None
        image_count = result.usage.image_count if result.usage else None
        outcome = 'ok'
        return result.output
    except (httpx2.TimeoutException, TimeoutError):
        raise LLMError('MODEL_TIMEOUT', '试穿请求超时，请查询原任务，不要重复生成。') from None
    except httpx2.HTTPError:
        raise LLMError('MODEL_NETWORK', '试穿连接中断，请查询原任务。') from None
    except (ValidationError,ValueError):
        raise LLMError('MODEL_RESPONSE', '阿里云试穿响应格式有误。') from None
    finally:
        _write_log({'event':'tryon_call','case_id':_request.get().case_id if _request.get() else str(uuid4()),'prompt_version':ALIYUN_TRYON_VERSION,'latency_ms':round((perf_counter()-started)*1000),'prompt_tokens':None,'completion_tokens':None,'degraded':False,'operation':method,'outcome':outcome,'provider_request_id':request_id,'image_count':image_count})


def aliyun_tryon_submit(person, garment, category, config):
    from app.models import ProviderTryon
    labels = {'tops':'上装','bottoms':'下装','one-pieces':'连衣裙或连体衣'}
    if category not in labels:
        raise LLMError('MODEL_RESPONSE', '此类服饰暂不支持试穿。')
    prompt = (ROOT/'prompts/tryon_edit.v1.md').read_text().split('\n',1)[1].format(category=labels[category])
    body = {'model':'wan2.7-image','input':{'messages':[{'role':'user','content':[{'image':aliyun_tryon_preflight(garment)},{'image':aliyun_tryon_preflight(person)},{'text':prompt}]}]},'parameters':{'size':'1K','n':1,'enable_sequential':False,'watermark':True,'seed':42}}
    result = _aliyun_task('POST','services/aigc/image-generation/generation',config,body)
    return ProviderTryon(id=result.task_id,status='starting')


def aliyun_tryon_download(url):
    from urllib.parse import urlsplit

    from app.services.community import MAX_IMAGE, _image
    u = urlsplit(url)
    if u.scheme != 'https' or u.username or u.password or u.port or u.fragment or u.hostname not in {'dashscope-result-bj.oss-cn-beijing.aliyuncs.com','dashscope-result-sh.oss-cn-shanghai.aliyuncs.com','dashscope-f4de.oss-accelerate.aliyuncs.com'}:
        raise LLMError('MODEL_RESPONSE', '试穿结果地址不受信任，已停止下载。')
    import logging
    class PrivateResultLog(logging.Filter):
        def filter(self, record):
            record.msg = '试穿结果HTTP请求（地址已隐藏）';record.args = ()
            return True
    logger = logging.getLogger('httpx2')
    if not any(type(f).__name__=='PrivateResultLog' for f in logger.filters):
        logger.addFilter(PrivateResultLog())
    try:
        async def download():
            async with _aliyun_http_client(timeout=20,follow_redirects=False) as t, t.stream('GET',url) as r:
                if r.status_code != 200:
                    raise LLMError('MODEL_NETWORK','试穿结果暂时无法下载，请查询原任务。')
                data = bytearray()
                async for chunk in r.aiter_bytes():
                    data.extend(chunk)
                    if len(data)>MAX_IMAGE:
                        raise LLMError('MODEL_RESPONSE','试穿图片超过10MB。')
                return bytes(data)
        data = _aliyun_bounded(download())
        mime,_ = _image(data)
        return 'data:'+mime+';base64,'+base64.b64encode(data).decode('ascii')
    except (httpx2.HTTPError, TimeoutError):
        raise LLMError('MODEL_NETWORK','试穿结果下载中断或超时，请查询原任务。') from None


def aliyun_tryon_status(task_id, config):
    import re

    from app.models import ProviderTryon
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,200}',task_id):
        raise LLMError('MODEL_RESPONSE','试穿任务编号无效。')
    result = _aliyun_task('GET','tasks/'+task_id,config)
    if result.task_id != task_id:
        raise LLMError('MODEL_RESPONSE','试穿任务编号不匹配。')
    state = {'PENDING':'in_queue','RUNNING':'processing','SUCCEEDED':'completed','FAILED':'failed','CANCELED':'failed','UNKNOWN':'unknown'}[result.task_status]
    output = None
    if state == 'completed':
        urls = [c.image for choice in result.choices for c in choice.message.content if c.image]
        if len(urls) != 1:
            raise LLMError('MODEL_RESPONSE','试穿结果图片数量不正确。')
        output = [aliyun_tryon_download(urls[0])]
    return ProviderTryon(id=task_id,status=state,output=output)
