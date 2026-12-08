from dataclasses import replace
from typing import Annotated

from fastapi import APIRouter, Body, Request
from fastapi.responses import JSONResponse

from app.auth_models import AuthView, MigrationPreview, SendCode, SentCode, VerifyCode
from app.db import connect_db
from app.routers.wardrobe import Database
from app.services import auth

router = APIRouter(prefix='/api/auth', tags=['手机号登录'])


def with_token(path, identity, token):
    from contextlib import closing
    with closing(connect_db(path)) as db:
        row = dict(db.execute('SELECT s.*,a.owner_id,a.phone_masked FROM auth_sessions s JOIN auth_accounts a ON a.id=s.account_id WHERE token_hash=?', (auth.digest(token),)).fetchone())
    return replace(identity, session=row, owner=row['owner_id'] or row['guest_id'], state='authenticated' if row['owner_id'] else 'pending')


def response(request, path, identity, token=None):
    result = JSONResponse(AuthView(**auth.view(path, identity)).model_dump())
    auth.cookies(result, request, identity, token)
    return result


@router.get('/session', response_model=AuthView)
def session(request: Request, path: Database):
    identity = request.state.auth
    auth.seed_anchor(path, identity)
    return response(request, path, identity)


@router.post('/sms/send', response_model=SentCode)
def send_code(request: Request, path: Database, body: SendCode):
    return auth.send_code(path, request.state.auth, body.phone, request.client.host if request.client else 'unknown')


@router.post('/sms/verify', response_model=AuthView)
def verify_code(request: Request, path: Database, body: VerifyCode):
    identity = request.state.auth
    token, guest_cookie = auth.verify_code(path, identity, body.phone, body.code, body.challenge_id)
    identity = replace(identity, guest_cookie=guest_cookie)
    return response(request, path, with_token(path, identity, token), token)


@router.get('/migration-preview', response_model=MigrationPreview)
def preview(request: Request, path: Database):
    return auth.preview(path, request.state.auth)


@router.post('/claim-guest', response_model=AuthView)
def claim(request: Request, path: Database, body: Annotated[dict, Body()]):
    auth.initialize_account(path, request.state.auth, True)
    token = request.cookies[auth.SESSION_COOKIE]
    return response(request, path, with_token(path, request.state.auth, token), token)


@router.post('/skip-migration', response_model=AuthView)
def skip(request: Request, path: Database, body: Annotated[dict, Body()]):
    auth.initialize_account(path, request.state.auth, False)
    token = request.cookies[auth.SESSION_COOKIE]
    return response(request, path, with_token(path, request.state.auth, token), token)


@router.post('/logout', response_model=AuthView)
def logout(request: Request, path: Database, body: Annotated[dict, Body()]):
    from uuid import uuid4
    identity = request.state.auth
    auth.logout(path, request.cookies.get(auth.SESSION_COOKIE))
    guest = str(uuid4()) if auth.is_claimed(path, identity.guest) else identity.guest
    cookie = auth.sign(path, 'guest', guest)
    next_identity = replace(identity, owner=guest, guest=guest, guest_cookie=cookie, session=None, state='guest')
    result = response(request, path, next_identity)
    result.delete_cookie(auth.SESSION_COOKIE, path='/api', secure=request.url.scheme == 'https', httponly=True, samesite='lax')
    return result
