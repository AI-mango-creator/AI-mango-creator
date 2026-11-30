"""JPEG附件兼容；模型只用离线替身，不发送用户照片或消耗真实额度。"""
from contextlib import closing

import pytest

from app.db import connect_db
from app.services.community import MAX_IMAGE, _image, _valid_jpeg
from app.tests.test_tryon_api import PHOTO
from app.tests.test_tryon_api import api as shared_api


@pytest.fixture
def api(tmp_path, monkeypatch):
    yield from shared_api.__wrapped__(tmp_path, monkeypatch)


def upload(http, data):
    token=http.get('/api/tryons/ticket?product_id=p1').json()['ticket']
    return http.post('/api/tryons',data={'product_id':'p1','ticket':token,'consent':'true'},files={'photo':('portrait.JPG',data,'image/jpeg')})


@pytest.mark.parametrize('metadata_marker', [False, True])
def test_jpeg_trailer_removed_before_storage_and_provider(api, metadata_marker):
    http,path,calls=api
    jpeg=PHOTO.read_bytes()
    if metadata_marker:
        # End-marker bytes inside a metadata segment must not truncate the image.
        payload=b'Exif\x00\x00\xff\xd9metadata'
        jpeg=jpeg[:2]+b'\xff\xe1'+(len(payload)+2).to_bytes(2,'big')+payload+jpeg[2:]
    _image(jpeg)
    data=jpeg+bytes(range(24))
    assert not _valid_jpeg(data)  # Preserve strict shared-validation behavior.
    response=upload(http,data)
    assert response.status_code==202,response.text
    assert len(calls)==1 and calls[0][0]==jpeg
    with closing(connect_db(path)) as db:
        relative=db.execute('select portrait_path from tryon_jobs where id=?',(response.json()['id'],)).fetchone()[0]
    assert (path.parent/relative).read_bytes()==jpeg


def test_truncated_jpeg_still_rejected_before_quota(api):
    http,path,calls=api
    response=upload(http,PHOTO.read_bytes()[:-2]+bytes(range(24)))
    assert response.status_code==422 and not calls
    assert '社区' not in response.json()['detail']
    with closing(connect_db(path)) as db:
        assert db.execute('select count(*) from tryon_jobs').fetchone()[0]==0
        assert db.execute('select count(*) from tryon_daily_quotas').fetchone()[0]==0


def test_original_size_limit_checked_before_removing_trailer(api):
    http,path,calls=api
    response=upload(http,PHOTO.read_bytes()+b'x'*MAX_IMAGE)
    assert response.status_code==413 and not calls
    with closing(connect_db(path)) as db:assert db.execute('select count(*) from tryon_jobs').fetchone()[0]==0
