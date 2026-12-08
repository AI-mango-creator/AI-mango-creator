"""Aliyun PNVS transport using short-lived ECS instance role credentials."""

import asyncio
import hashlib
import hmac
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path
from types import MappingProxyType
from urllib.parse import urlencode
from uuid import uuid4

import httpx2 as httpx
from fastapi import HTTPException

_METADATA_URL = 'http://100.100.100.200/latest/'
_PNVS_HOST = 'dypnsapi.aliyuncs.com'
_ALGORITHM = 'ACS3-HMAC-SHA256'
_TOTAL_TIMEOUT_SECONDS = 8
_ROLE_NAME = re.compile(r'[A-Za-z0-9.-]{1,64}')
_BUDGET_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}')
_PHONE_NUMBER = re.compile(r'1[3-9][0-9]{9}')
_ACCESS_KEY_ID = re.compile(r'[A-Za-z0-9._-]+')
_VISIBLE_ASCII = re.compile(r'[\x21-\x7e]+')
_UNAVAILABLE = '短信验证码服务暂不可用，请稍后再试。'
_DEFAULTS = MappingProxyType({
    'provider': 'aliyun-pnvs',
    'ram_role': '',
    'sign_name': '',
    'template_code': '',
    'enabled': False,
    'send_limit': 0,
    'budget_id': 'initial',
})


def configuration(path: Path) -> dict:
    """Return safe defaults unless the operator's configuration is usable."""
    override = os.environ.get('ALIYUN_SMS_CONFIG')
    config_path = Path(override) if override else path.parent / 'sms-auth.json'
    try:
        raw = json.loads(config_path.read_text(encoding='utf-8'))
    except (OSError, ValueError, RecursionError):
        return dict(_DEFAULTS)
    if not isinstance(raw, dict) or raw.get('provider') != _DEFAULTS['provider']:
        return dict(_DEFAULTS)

    role = raw.get('ram_role')
    if not isinstance(role, str) or not _ROLE_NAME.fullmatch(role) or role in ('.', '..'):
        return dict(_DEFAULTS)
    sign = raw.get('sign_name')
    template = raw.get('template_code')
    if not all(isinstance(value, str) and value.strip() for value in (sign, template)):
        return dict(_DEFAULTS)
    limit = raw.get('send_limit', 0)
    if type(limit) is not int or limit < 0:
        return dict(_DEFAULTS)
    budget_id = raw.get('budget_id', _DEFAULTS['budget_id'])
    if not isinstance(budget_id, str) or not _BUDGET_ID.fullmatch(budget_id):
        return dict(_DEFAULTS)
    return {
        'provider': _DEFAULTS['provider'],
        'ram_role': role,
        'sign_name': sign.strip(),
        'template_code': template.strip(),
        'enabled': raw.get('enabled') is True and limit > 0,
        'send_limit': limit,
        'budget_id': budget_id,
    }


async def _credentials(client: httpx.AsyncClient, role: str) -> tuple[str, str, str]:
    token_response = await client.put(
        _METADATA_URL + 'api/token',
        headers={'X-aliyun-ecs-metadata-token-ttl-seconds': '60'},
        timeout=1.0,
    )
    token_response.raise_for_status()
    token = token_response.text.strip()
    if not _VISIBLE_ASCII.fullmatch(token):
        raise ValueError
    response = await client.get(
        _METADATA_URL + 'meta-data/ram/security-credentials/' + role,
        headers={'X-aliyun-ecs-metadata-token': token},
        timeout=1.0,
    )
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict) or data.get('Code') != 'Success':
        raise ValueError
    key_id = data.get('AccessKeyId')
    secret = data.get('AccessKeySecret')
    security_token = data.get('SecurityToken')
    if not isinstance(key_id, str) or not _ACCESS_KEY_ID.fullmatch(key_id):
        raise ValueError
    if not all(isinstance(value, str) and _VISIBLE_ASCII.fullmatch(value)
               for value in (secret, security_token)):
        raise ValueError
    return key_id, secret, security_token


def _signed_headers(
    action: str, body: bytes, key_id: str, secret: str, security_token: str,
) -> dict[str, str]:
    body_hash = hashlib.sha256(body).hexdigest()
    headers = {
        'content-type': 'application/x-www-form-urlencoded',
        'host': _PNVS_HOST,
        'x-acs-action': action,
        'x-acs-content-sha256': body_hash,
        'x-acs-date': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'x-acs-security-token': security_token,
        'x-acs-signature-nonce': uuid4().hex,
        'x-acs-version': '2017-05-25',
    }
    names = sorted(headers)
    signed_headers = ';'.join(names)
    canonical_headers = ''.join(f'{name}:{headers[name]}\n' for name in names)
    canonical = f'POST\n/\n\n{canonical_headers}\n{signed_headers}\n{body_hash}'
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    signature = hmac.digest(secret.encode(), f'{_ALGORITHM}\n{digest}'.encode(), 'sha256').hex()
    headers['authorization'] = (
        f'{_ALGORITHM} Credential={key_id},SignedHeaders={signed_headers},Signature={signature}'
    )
    return headers


async def _request(action: str, params: dict[str, str], role: str) -> dict:
    try:
        async with asyncio.timeout(_TOTAL_TIMEOUT_SECONDS):
            async with httpx.AsyncClient(
                trust_env=False, follow_redirects=False, timeout=5.0,
            ) as client:
                credentials = await _credentials(client, role)
                body = urlencode(params).encode('ascii')
                headers = _signed_headers(action, body, *credentials)
                response = await client.post(f'https://{_PNVS_HOST}/', headers=headers, content=body)
                response.raise_for_status()
                payload = response.json()
    except (httpx.HTTPError, TimeoutError, ValueError, RecursionError):
        raise HTTPException(503, _UNAVAILABLE) from None
    return payload if isinstance(payload, dict) else {}


def _call(action: str, params: dict[str, str], role: str) -> dict:
    # Close without waiting for the system DNS resolver after a timed-out request.
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(_request(action, params, role))
    finally:
        loop.close()


def _inputs(path: Path, phone: str, out_id: str) -> tuple[dict, dict[str, str]]:
    config = configuration(path)
    if not config['enabled'] or config['send_limit'] <= 0:
        raise HTTPException(503, '短信验证码服务暂未开放。')
    number = phone.removeprefix('+86')
    if not _PHONE_NUMBER.fullmatch(number):
        raise HTTPException(400, '请输入有效的中国大陆手机号。')
    if not out_id.strip():
        raise HTTPException(400, '验证请求无效，请重新获取验证码。')
    return config, {'PhoneNumber': number, 'CountryCode': '86', 'OutId': out_id}


def send(phone: str, out_id: str, path: Path) -> None:
    config, params = _inputs(path, phone, out_id)
    params.update({
        'SignName': config['sign_name'],
        'TemplateCode': config['template_code'],
        'TemplateParam': '{"code":"##code##","min":"5"}',
        'CodeType': '1',
        'CodeLength': '6',
        'ValidTime': '300',
        'DuplicatePolicy': '1',
        'Interval': '60',
        'ReturnVerifyCode': 'false',
        'AutoRetry': '0',
    })
    response = _call('SendSmsVerifyCode', params, config['ram_role'])
    if response.get('Code') != 'OK' or response.get('Success') is not True:
        raise HTTPException(503, _UNAVAILABLE)


def verify(phone: str, code: str, out_id: str, path: Path) -> bool:
    config, params = _inputs(path, phone, out_id)
    if not re.fullmatch(r'[0-9]{6}', code):
        return False
    params['VerifyCode'] = code
    response = _call('CheckSmsVerifyCode', params, config['ram_role'])
    model = response.get('Model')
    return (
        response.get('Code') == 'OK'
        and response.get('Success') is True
        and isinstance(model, dict)
        and model.get('VerifyResult') == 'PASS'
    )
