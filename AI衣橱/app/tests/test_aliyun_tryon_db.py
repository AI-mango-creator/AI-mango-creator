from contextlib import closing

import pytest
from fastapi import HTTPException

from app.db import (
    connect_db,
    init_db,
    initialize_tryon_budget,
    issue_tryon_ticket,
    reserve_tryon,
)
from app.tests.test_tryon_db import A, B, ready


def test_budget_shared_across_databases_and_clear_keeps_spent(tmp_path):
    budget=tmp_path/'budget.db'
    initialize_tryon_budget(budget)
    paths=[tmp_path/'a.db',tmp_path/'b.db']
    for p in paths: ready(p)
    def submit(p,owner):
        return reserve_tryon(p,owner,'p1',issue_tryon_ticket(p,owner,'p1')['ticket'],'digest',provider_version='aliyun.wan2.7-image.tryon-v1',provider_base_url='https://dashscope.aliyuncs.com',budget_path=budget)
    for i in range(3):
        row,_=submit(paths[i%2],A if i%2==0 else B)
        assert row['provider_version']=='aliyun.wan2.7-image.tryon-v1'
    with closing(connect_db(paths[0])) as db, db: db.execute('DELETE FROM tryon_jobs')
    init_db(budget)
    with pytest.raises(HTTPException) as exc: submit(paths[1],A)
    assert exc.value.status_code==429
    with closing(connect_db(budget)) as db:
        assert db.execute('select spent from tryon_provider_budgets').fetchone()[0]==3


def test_provider_migration_replay_and_same_database_budget(tmp_path):
    p=tmp_path/'app.db';ready(p)
    initialize_tryon_budget(p)
    token=issue_tryon_ticket(p,A,'p1')['ticket']
    kw={'provider_version': 'aliyun.wan2.7-image.tryon-v1','budget_path': p}
    first=reserve_tryon(p,A,'p1',token,'digest',**kw)
    assert reserve_tryon(p,A,'p1',token,'digest',**kw)==(first[0],True)
    with closing(connect_db(p)) as db,db:db.execute('pragma user_version=7')
    init_db(p)
    with closing(connect_db(p)) as db:assert db.execute('select spent from tryon_provider_budgets').fetchone()[0]==1


def test_missing_budget_is_closed_not_recreated(tmp_path):
    p=tmp_path/'jobs.db';ready(p)
    with pytest.raises(HTTPException) as e:
        reserve_tryon(p,A,'p1',issue_tryon_ticket(p,A,'p1')['ticket'],'x',provider_version='aliyun.wan2.7-image.tryon-v1',budget_path=tmp_path/'missing.db')
    assert e.value.status_code==503
    assert not (tmp_path/'missing.db').exists()
