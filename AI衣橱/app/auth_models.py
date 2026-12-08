from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models import SourcedModel, sourced


class AuthAccount(SourcedModel):
    id: str = sourced('derived')
    phone_hmac: str = sourced('derived')
    phone_masked: str = sourced('derived')
    owner_id: str | None = sourced('derived', default=None)
    created_at: float = sourced('derived')


class AuthSession(SourcedModel):
    token_hash: str = sourced('derived')
    account_id: str = sourced('derived')
    guest_id: str = sourced('derived')
    browser_hash: str = sourced('derived')
    anchor_hash: str = sourced('derived')
    csrf: str = sourced('derived')
    version: str = sourced('derived')
    expires_at: float = sourced('derived')
    revoked: int = sourced('derived', default=0)


class SmsChallenge(SourcedModel):
    id: str = sourced('derived')
    phone_hmac: str = sourced('derived')
    guest_id: str = sourced('derived')
    guest_hash: str = sourced('derived')
    browser_hash: str = sourced('derived')
    ip_hash: str = sourced('derived')
    budget_id: str = sourced('derived')
    created_at: float = sourced('derived')
    expires_at: float = sourced('derived')
    attempts: int = sourced('derived', default=0)
    state: str = sourced('derived')


class DeviceQuota(SourcedModel):
    anchor_hash: str = sourced('derived')
    day: str = sourced('derived')
    recognition: int = sourced('derived', default=0)
    composition: int = sourced('derived', default=0)
    tryon: int = sourced('derived', default=0)
    points_claimed: int = sourced('derived', default=0)


class AuthView(BaseModel):
    state: Literal['guest', 'pending', 'authenticated']
    owner_id: str
    identity_version: str
    csrf: str
    phone_masked: str | None = None
    sms_available: bool


class SendCode(BaseModel):
    model_config = ConfigDict(extra='forbid')
    phone: str = Field(min_length=11, max_length=16)


class VerifyCode(SendCode):
    challenge_id: str = Field(min_length=16, max_length=100)
    code: str = Field(pattern=r'^\d{6}$')


class SentCode(BaseModel):
    challenge_id: str
    retry_after: int = 60


class MigrationPreview(BaseModel):
    wardrobe: int
    profiles: int
    tryons: int
    outfits: int
    ootds: int
