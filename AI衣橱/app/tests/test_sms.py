import asyncio
import hashlib
import hmac
import json
import logging
import traceback
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from urllib.parse import parse_qs

import httpx2 as httpx
import pytest
from fastapi import HTTPException

from app.services import sms

PHONE = '17000000000'
OUT_ID = 'test-challenge'
CODE = '000000'
CONFIG = {
    'provider': 'aliyun-pnvs',
    'ram_role': 'TestSmsRole',
    'sign_name': '测试签名',
    'template_code': '100001',
    'enabled': True,
    'send_limit': 2,
}
CREDENTIALS = {
    'Code': 'Success',
    'AccessKeyId': 'STS.test-key-id',
    'AccessKeySecret': 'test-key-secret',
    'SecurityToken': 'test-temporary-credential',
}
TOKEN = 'test-metadata-token'
METADATA_URL = 'http://100.100.100.200/latest/'
PNVS_URL = 'https://dypnsapi.aliyuncs.com/'


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    monkeypatch.delenv('ALIYUN_SMS_CONFIG', raising=False)
    return tmp_path / 'wardrobe.db'


def write_config(db_path, **overrides):
    (db_path.parent / 'sms-auth.json').write_text(
        json.dumps({**CONFIG, **overrides}), encoding='utf-8'
    )


def mock_transport(monkeypatch, handler):
    async_client = httpx.AsyncClient

    def client(**kwargs):
        assert kwargs['trust_env'] is False
        assert kwargs.get('follow_redirects', False) is False
        return async_client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(httpx, 'AsyncClient', client)


def mock_pnvs(monkeypatch, provider, credentials=CREDENTIALS):
    requests = []

    def handler(request):
        requests.append(request)
        url = str(request.url)
        if url == METADATA_URL + 'api/token':
            assert request.method == 'PUT'
            assert request.headers['x-aliyun-ecs-metadata-token-ttl-seconds'] == '60'
            return httpx.Response(200, text=TOKEN)
        if url == METADATA_URL + 'meta-data/ram/security-credentials/TestSmsRole':
            assert request.method == 'GET'
            assert request.headers['x-aliyun-ecs-metadata-token'] == TOKEN
            return httpx.Response(200, json=credentials)
        assert url == PNVS_URL
        assert request.method == 'POST'
        assert 'x-aliyun-ecs-metadata-token' not in request.headers
        return provider(request)

    mock_transport(monkeypatch, handler)
    return requests


def assert_signature(request, action):
    headers = request.headers
    assert headers['x-acs-action'] == action
    assert headers['x-acs-version'] == '2017-05-25'
    assert headers['x-acs-security-token'] == CREDENTIALS['SecurityToken']
    assert headers['content-type'] == 'application/x-www-form-urlencoded'
    algorithm, authorization = headers['authorization'].split(' ', 1)
    assert algorithm == 'ACS3-HMAC-SHA256'
    fields = dict(item.split('=', 1) for item in authorization.split(','))
    assert fields['Credential'] == CREDENTIALS['AccessKeyId']
    signed_headers = (
        'content-type;host;x-acs-action;x-acs-content-sha256;x-acs-date;'
        'x-acs-security-token;x-acs-signature-nonce;x-acs-version'
    )
    assert fields['SignedHeaders'] == signed_headers
    payload_hash = hashlib.sha256(request.content).hexdigest()
    assert headers['x-acs-content-sha256'] == payload_hash
    canonical = 'POST\n/\n\n'
    canonical += ''.join(f'{name}:{headers[name]}\n' for name in signed_headers.split(';'))
    canonical += f'\n{signed_headers}\n{payload_hash}'
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    signature = hmac.digest(
        CREDENTIALS['AccessKeySecret'].encode(), f'ACS3-HMAC-SHA256\n{digest}'.encode(), 'sha256'
    ).hex()
    assert fields['Signature'] == signature
    assert CREDENTIALS['AccessKeySecret'].encode() not in request.content


def test_missing_configuration_is_disabled_and_defaults_are_independent(db_path):
    first = sms.configuration(db_path)
    assert first['enabled'] is False
    assert first['send_limit'] == 0
    assert first['budget_id'] == 'initial'
    first['enabled'] = True
    assert sms.configuration(db_path)['enabled'] is False


def test_configuration_reads_override_and_excludes_extra_keys(db_path, monkeypatch):
    write_config(db_path, enabled=False)
    override = db_path.parent / 'override.json'
    config = {**CONFIG, 'budget_id': 'dec06_test-2'}
    override.write_text(json.dumps({**config, **CREDENTIALS}), encoding='utf-8')
    monkeypatch.setenv('ALIYUN_SMS_CONFIG', str(override))
    assert sms.configuration(db_path) == config


def test_existing_configuration_uses_initial_budget(db_path):
    write_config(db_path)
    assert sms.configuration(db_path) == {**CONFIG, 'budget_id': 'initial'}


@pytest.mark.parametrize('overrides', [
    {'enabled': False},
    {'enabled': 'true'},
    {'provider': 'another-provider'},
    {'ram_role': ''},
    {'ram_role': '../../hostname'},
    {'ram_role': '..'},
    {'ram_role': 'role%2fhostname'},
    {'sign_name': ' '},
    {'template_code': ''},
    {'send_limit': 0},
    {'send_limit': -1},
    {'send_limit': True},
    {'budget_id': ''},
    {'budget_id': None},
    {'budget_id': 123},
    {'budget_id': 'bad/identifier'},
    {'budget_id': ' padded '},
    {'budget_id': 'a' * 65},
])
def test_invalid_or_disabled_configuration_never_makes_network_calls(
    db_path, monkeypatch, overrides
):
    write_config(db_path, **overrides)
    mock_transport(monkeypatch, lambda _: pytest.fail('disabled request reached the transport'))
    assert sms.configuration(db_path)['enabled'] is False
    with pytest.raises(HTTPException) as error:
        sms.send(PHONE, OUT_ID, db_path)
    assert error.value.status_code == 503
    with pytest.raises(HTTPException) as error:
        sms.verify(PHONE, CODE, OUT_ID, db_path)
    assert error.value.status_code == 503


def test_invalid_json_disables_configuration(db_path):
    (db_path.parent / 'sms-auth.json').write_text('{', encoding='utf-8')
    assert sms.configuration(db_path)['enabled'] is False


def test_send_uses_imdsv2_and_signed_pnvs_form_without_pii_in_logs(
    db_path, monkeypatch, caplog
):
    write_config(db_path)
    requests = mock_pnvs(
        monkeypatch, lambda _: httpx.Response(200, json={'Code': 'OK', 'Success': True})
    )
    with caplog.at_level(logging.DEBUG):
        assert sms.send('+86' + PHONE, OUT_ID, db_path) is None
    assert [request.method for request in requests] == ['PUT', 'GET', 'POST']
    pnvs = requests[-1]
    assert_signature(pnvs, 'SendSmsVerifyCode')
    assert parse_qs(pnvs.content.decode()) == {
        'PhoneNumber': [PHONE],
        'CountryCode': ['86'],
        'OutId': [OUT_ID],
        'SignName': [CONFIG['sign_name']],
        'TemplateCode': ['100001'],
        'TemplateParam': ['{"code":"##code##","min":"5"}'],
        'CodeType': ['1'],
        'CodeLength': ['6'],
        'ValidTime': ['300'],
        'DuplicatePolicy': ['1'],
        'Interval': ['60'],
        'ReturnVerifyCode': ['false'],
        'AutoRetry': ['0'],
    }
    for private in (PHONE, TOKEN, *CREDENTIALS.values(), pnvs.headers['authorization']):
        assert private not in caplog.text


@pytest.mark.parametrize(('response', 'accepted'), [
    ({'Code': 'OK', 'Success': True, 'Model': {'VerifyResult': 'PASS'}}, True),
    ({'Code': 'OK', 'Success': True, 'Model': {'VerifyResult': 'UNKNOWN'}}, False),
    ({'Code': 'OK', 'Success': False, 'Model': {'VerifyResult': 'PASS'}}, False),
    ({'Code': 'OK', 'Success': 'true', 'Model': {'VerifyResult': 'PASS'}}, False),
    ({'Code': 'OK', 'Success': 1, 'Model': {'VerifyResult': 'PASS'}}, False),
    ({'Code': 'ERROR', 'Success': True, 'Model': {'VerifyResult': 'PASS'}}, False),
    ({'Code': 'OK', 'Success': True, 'Model': 'PASS'}, False),
    ({'Code': 'OK', 'Success': True}, False),
    (['PASS'], False),
])
def test_verify_requires_explicit_pass(db_path, monkeypatch, response, accepted):
    write_config(db_path)
    requests = mock_pnvs(monkeypatch, lambda _: httpx.Response(200, json=response))
    assert sms.verify(PHONE, CODE, OUT_ID, db_path) is accepted
    assert len(requests) == 3
    pnvs = requests[-1]
    assert_signature(pnvs, 'CheckSmsVerifyCode')
    assert parse_qs(pnvs.content.decode()) == {
        'PhoneNumber': [PHONE], 'CountryCode': ['86'], 'OutId': [OUT_ID], 'VerifyCode': [CODE]
    }


def test_missing_sts_token_prevents_pnvs_request(db_path, monkeypatch):
    write_config(db_path)
    requests = mock_pnvs(
        monkeypatch,
        lambda _: pytest.fail('PNVS used an incomplete credential'),
        {**CREDENTIALS, 'SecurityToken': ''},
    )
    with pytest.raises(HTTPException) as error:
        sms.send(PHONE, OUT_ID, db_path)
    assert error.value.status_code == 503
    assert len(requests) == 2


@pytest.mark.parametrize('status', [302, 500])
def test_metadata_http_failure_never_follows_redirects_or_uses_imdsv1(
    db_path, monkeypatch, status
):
    write_config(db_path)
    requests = []

    def deny_token(request):
        requests.append(request)
        return httpx.Response(status, headers={'location': 'https://redirect.invalid/'})

    mock_transport(monkeypatch, deny_token)
    with pytest.raises(HTTPException) as error:
        sms.send(PHONE, OUT_ID, db_path)
    assert error.value.status_code == 503
    assert len(requests) == 1


def test_send_timeout_is_sanitized_and_never_retried(db_path, monkeypatch, caplog):
    write_config(db_path)
    private = f'{PHONE} {CODE} {TOKEN} {CREDENTIALS["AccessKeySecret"]}'

    def timeout(request):
        raise httpx.ReadTimeout(private, request=request)

    requests = mock_pnvs(monkeypatch, timeout)
    with caplog.at_level(logging.DEBUG), pytest.raises(HTTPException) as error:
        sms.send(PHONE, OUT_ID, db_path)
    assert error.value.status_code == 503
    assert len(requests) == 3
    assert '短信' in str(error.value.detail)
    trace = ''.join(traceback.format_exception(error.value))
    for value in private.split():
        assert value not in trace
        assert value not in caplog.text


def test_total_deadline_cancels_a_stalled_request_without_retry(db_path, monkeypatch):
    write_config(db_path)
    monkeypatch.setattr(sms, '_TOTAL_TIMEOUT_SECONDS', 0.01)
    events = []

    async def stall(request):
        events.append(request.method)
        try:
            await asyncio.Event().wait()
        finally:
            events.append('canceled')

    requests = mock_pnvs(monkeypatch, stall)
    with pytest.raises(HTTPException) as error:
        sms.send(PHONE, OUT_ID, db_path)
    assert error.value.status_code == 503
    assert len(requests) == 3
    assert events == ['POST', 'canceled']


def test_total_deadline_does_not_wait_on_blocked_dns(db_path, monkeypatch):
    write_config(db_path)
    monkeypatch.setattr(sms, '_TOTAL_TIMEOUT_SECONDS', 0.05)
    release_resolver = Event()
    resolver_started = Event()

    def resolve():
        resolver_started.set()
        release_resolver.wait()

    async def stall(request):
        await asyncio.get_running_loop().run_in_executor(None, resolve)

    mock_pnvs(monkeypatch, stall)
    with ThreadPoolExecutor(max_workers=1) as caller:
        result = caller.submit(sms.send, PHONE, OUT_ID, db_path)
        try:
            assert resolver_started.wait(1.0)
            with pytest.raises(HTTPException) as error:
                result.result(timeout=1.0)
            assert error.value.status_code == 503
        finally:
            release_resolver.set()


def test_send_rejects_unsuccessful_service_response(db_path, monkeypatch):
    write_config(db_path)
    requests = mock_pnvs(monkeypatch, lambda _: httpx.Response(200, json={
        'Code': 'OK', 'Success': False, 'Message': PHONE,
    }))
    with pytest.raises(HTTPException) as error:
        sms.send(PHONE, OUT_ID, db_path)
    assert error.value.status_code == 503
    assert PHONE not in str(error.value)
    assert len(requests) == 3
