from contextlib import closing

import pytest

from app.db import connect_db, initialize_tryon_budget
from app.llm import client
from app.models import ProviderTryon
from app.tests.test_tryon_api import (
    PHOTO,
    create,
)
from app.tests.test_tryon_api import (
    api as shared_api,
)


@pytest.fixture
def api(tmp_path,monkeypatch):
    yield from shared_api.__wrapped__(tmp_path,monkeypatch)


def test_aliyun_consent_budget_and_local_completion(api,monkeypatch,tmp_path):
    http,_path,_=api
    config={'key':'private','base':'https://dashscope.aliyuncs.com','version':client.ALIYUN_TRYON_VERSION,'budget_path':str(tmp_path/'budget.db')}
    initialize_tryon_budget(tmp_path/'budget.db')
    monkeypatch.setattr(client,'tryon_configuration',lambda *args:config)
    monkeypatch.setattr(client,'_configuration',lambda:(_ for _ in ()).throw(AssertionError('must not read chat config')))
    calls=[]
    monkeypatch.setattr(client,'aliyun_tryon_submit',lambda *a:(calls.append(1) or ProviderTryon(id='ali-task')))
    import base64
    monkeypatch.setattr(client,'aliyun_tryon_status',lambda *a:ProviderTryon(id='ali-task',status='completed',output=['data:image/jpeg;base64,'+base64.b64encode(PHOTO.read_bytes()).decode()]))
    assert http.get('/api/tryons/config').status_code==200
    assert create(http).status_code==409
    token=http.get('/api/tryons/ticket?product_id=p1').json()['ticket']
    def send():return http.post('/api/tryons',data={'product_id':'p1','ticket':token,'consent':'true','consent_version':client.ALIYUN_TRYON_VERSION},files={'photo':('p.jpg',PHOTO.read_bytes(),'image/jpeg')})
    r=send();assert r.status_code==202,r.text
    assert send().json()['id']==r.json()['id'] and len(calls)==1
    result=http.get('/api/tryons/'+r.json()['id']).json()
    assert result['version']==client.ALIYUN_TRYON_VERSION and result['has_result']
    assert 'private' not in http.get('/api/tryons/config').text
    with closing(connect_db(tmp_path/'budget.db')) as db:assert db.execute('select spent from tryon_provider_budgets').fetchone()[0]==1


def test_aliyun_consent_cannot_switch_to_fashn(api,monkeypatch):
    http,_path,_calls=api
    token=http.get('/api/tryons/ticket?product_id=p1').json()['ticket']
    r=http.post('/api/tryons',data={'product_id':'p1','ticket':token,'consent':'true','consent_version':client.ALIYUN_TRYON_VERSION},files={'photo':('p.jpg',PHOTO.read_bytes(),'image/jpeg')})
    assert r.status_code==409 and not _calls


def test_readonly_rate_limit_keeps_original_task(api,monkeypatch,tmp_path):
    from app.llm.errors import LLMError
    http,path,_=api
    budget=tmp_path/'budget.db';initialize_tryon_budget(budget)
    config={'key':'private','base':'https://dashscope.aliyuncs.com','version':client.ALIYUN_TRYON_VERSION,'budget_path':str(budget)}
    monkeypatch.setattr(client,'tryon_configuration',lambda *args:config)
    submissions=[]
    monkeypatch.setattr(client,'aliyun_tryon_submit',lambda *a:(submissions.append(1) or ProviderTryon(id='ali-task')))
    def busy(*args):raise LLMError('MODEL_RATE_LIMIT','繁忙，请稍后查询原任务。',http_status=429)
    monkeypatch.setattr(client,'aliyun_tryon_status',busy)
    ticket=http.get('/api/tryons/ticket?product_id=p1').json()['ticket']
    r=http.post('/api/tryons',data={'product_id':'p1','ticket':ticket,'consent':'true','consent_version':client.ALIYUN_TRYON_VERSION},files={'photo':('p.jpg',PHOTO.read_bytes(),'image/jpeg')})
    assert r.status_code==202
    result=http.get('/api/tryons/'+r.json()['id']).json()
    assert result['status']=='starting' and submissions==[1]
    with closing(connect_db(path)) as db:assert db.execute('select error_kind from tryon_jobs where id=?',(result['id'],)).fetchone()[0]=='MODEL_RATE_LIMIT'
    with closing(connect_db(budget)) as db:assert db.execute('select spent from tryon_provider_budgets').fetchone()[0]==1
