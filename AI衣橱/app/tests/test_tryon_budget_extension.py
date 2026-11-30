from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest
from fastapi import HTTPException

from app import db as store
from app.llm import client
from app.services.tryon import configuration_view
from app.tests.test_tryon_db import A, B, ready


def test_extension_requires_existing_exhausted_budget_and_never_resets(tmp_path):
    p=tmp_path/'budget.db'
    with pytest.raises(HTTPException):store.authorize_tryon_extension(p)
    assert not p.exists()
    store.initialize_tryon_budget(p)
    with pytest.raises(HTTPException):store.authorize_tryon_extension(p)
    with closing(store.connect_db(p)) as db,db:db.execute("update tryon_provider_budgets set spent=3 where id='t24-initial'")
    store.authorize_tryon_extension(p)
    with closing(store.connect_db(p)) as db,db:db.execute("update tryon_provider_budgets set spent=1 where id='t27-20261130'")
    store.authorize_tryon_extension(p)
    with closing(store.connect_db(p)) as db:
        assert [tuple(r) for r in db.execute('select id,spent from tryon_provider_budgets order by id')]==[('t24-initial',3),('t27-20261130',1)]


def test_extension_is_globally_bounded_across_devices_databases_and_restart(tmp_path):
    p=tmp_path/'budget.db';store.initialize_tryon_budget(p)
    with closing(store.connect_db(p)) as db,db:db.execute("update tryon_provider_budgets set spent=3")
    store.authorize_tryon_extension(p)
    paths=[tmp_path/'a.db',tmp_path/'b.db']
    for path in paths:ready(path)
    def submit(i):
        path=paths[i%2];owner=A if i%2==0 else B
        try:
            return store.reserve_tryon(path,owner,'p1',store.issue_tryon_ticket(path,owner,'p1')['ticket'],str(i),provider_version=client.ALIYUN_TRYON_VERSION,budget_path=p)[0]['id']
        except HTTPException as e:return e.status_code
    with ThreadPoolExecutor(max_workers=6) as pool:results=list(pool.map(submit,range(6)))
    assert len([r for r in results if isinstance(r,str)])==3
    assert results.count(429)==3
    store.init_db(p);store.authorize_tryon_extension(p)
    with closing(store.connect_db(p)) as db:
        assert [r[0] for r in db.execute('select spent from tryon_provider_budgets order by id')]==[3,3]
    assert submit(8)==429


def test_configuration_reports_new_batch_and_explicit_exhaustion(tmp_path,monkeypatch):
    p=tmp_path/'budget.db';store.initialize_tryon_budget(p)
    monkeypatch.delenv('APP_SHARE_MODE',raising=False)
    monkeypatch.setattr(client,'tryon_configuration',lambda:{'version':client.ALIYUN_TRYON_VERSION,'budget_path':str(p)})
    with closing(store.connect_db(p)) as db,db:db.execute('update tryon_provider_budgets set spent=3')
    assert configuration_view()['remaining']==0
    store.authorize_tryon_extension(p)
    assert configuration_view()['remaining']==3 and configuration_view()['enabled']
    with closing(store.connect_db(p)) as db,db:db.execute("update tryon_provider_budgets set spent=3 where id='t27-20261130'")
    view=configuration_view()
    assert view['remaining']==0 and not view['enabled'] and '用完' in view['message']
