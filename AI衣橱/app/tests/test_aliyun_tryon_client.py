import asyncio
import json
import logging

import pytest

from app.llm import client
from app.llm.errors import LLMError
from app.tests.test_tryon_api import PHOTO


def test_aliyun_async_contract_and_no_sensitive_log(monkeypatch,tmp_path):
    monkeypatch.setenv('TRYON_PROVIDER','aliyun');monkeypatch.setenv('DASHSCOPE_API_KEY','test-secret');monkeypatch.setenv('TRYON_BASE_URL','https://dashscope.aliyuncs.com')
    monkeypatch.setattr(client,'ENV_PATH',tmp_path/'.env');monkeypatch.setattr(client,'LOG_PATH',tmp_path/'calls.log')
    calls=[]
    class R:
        status_code=200
        content=json.dumps({'output':{'task_id':'remote-1','task_status':'PENDING'}}).encode()
        def json(self):return json.loads(self.content)
    class T:
        def __init__(self,**kw):assert kw['timeout']<=20
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def post(self,url,**kw):calls.append((url,kw));return R()
    monkeypatch.setattr(client,'_aliyun_http_client',T)
    config=client.tryon_configuration()
    result=client.aliyun_tryon_submit(PHOTO.read_bytes(),PHOTO.read_bytes(),'tops',config)
    assert result.id=='remote-1' and len(calls)==1
    url,kw=calls[0];assert url.endswith('/api/v1/services/aigc/image-generation/generation')
    assert kw['headers']['X-DashScope-Async']=='enable'
    assert kw['json']['parameters']['n']==1 and not kw['json']['parameters']['enable_sequential']
    assert kw['json']['model']=='wan2.7-image'
    assert 'test-secret' not in (tmp_path/'calls.log').read_text()


def test_rejects_result_urls_before_network():
    for url in ['http://127.0.0.1/x','https://evil.example/x','https://dashscope-result-bj.oss-cn-beijing.aliyuncs.com.evil.com/x','https://u:p@dashscope-result-bj.oss-cn-beijing.aliyuncs.com/x']:
        with pytest.raises(LLMError):client.aliyun_tryon_download(url)


def test_result_download_hides_signed_url_in_transport_logs(monkeypatch, caplog):
    url='https://dashscope-f4de.oss-accelerate.aliyuncs.com/result.png?Signature=private-signature'
    class R:
        status_code=200
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def aiter_bytes(self):yield PHOTO.read_bytes()
    class T:
        def __init__(self,**kw):assert kw=={'timeout':20,'follow_redirects':False}
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        def stream(self,method,target):
            assert method=='GET' and target==url
            logging.getLogger('httpx2').info('HTTP Request: GET %s',target)
            return R()
    monkeypatch.setattr(client,'_aliyun_http_client',T)
    with caplog.at_level(logging.INFO):
        assert client.aliyun_tryon_download(url).startswith('data:image/jpeg;base64,')
    assert '地址已隐藏' in caplog.text
    assert 'private-signature' not in caplog.text and 'Signature' not in caplog.text


def test_unknown_task_is_not_reported_as_failed(monkeypatch):
    from app.models import AliyunTaskOutput
    monkeypatch.setattr(client,'_aliyun_task',lambda *a:AliyunTaskOutput(task_id='remote-1',task_status='UNKNOWN'))
    assert client.aliyun_tryon_status('remote-1',{}).status=='unknown'


def test_old_fashn_job_uses_fashn_credentials(monkeypatch,tmp_path):
    monkeypatch.setattr(client,'LOG_PATH',tmp_path/'calls.log')
    providers=[]
    monkeypatch.setattr(client,'tryon_configuration',lambda provider:(providers.append(provider) or 'old-fashn-key'))
    class R:
        status_code=200
        content=b'{"id":"old-task","status":"processing"}'
        def json(self):return json.loads(self.content)
    class T:
        def __init__(self,**kw):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def get(self,url,**kw):
            assert kw['headers']['Authorization']=='Bearer old-fashn-key'
            return R()
    monkeypatch.setattr(client,'_tryon_http_client',T)
    assert client.tryon_status('old-task').status=='processing'
    assert providers==['fashn']


def test_aliyun_wall_deadline_cancels_request_without_retry(monkeypatch):
    calls=[]
    original=asyncio.wait_for
    async def fast_timeout(operation,timeout):
        assert timeout==20
        return await original(operation,.01)
    async def stalled_request():
        calls.append('started')
        try:await asyncio.Event().wait()
        finally:calls.append('cancelled')
    monkeypatch.setattr(asyncio,'wait_for',fast_timeout)
    with pytest.raises(TimeoutError):client._aliyun_bounded(stalled_request())
    assert calls==['started','cancelled']
