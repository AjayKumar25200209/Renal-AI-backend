from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email_or_phone: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class TokenValidationResponse(BaseModel):
    is_valid: bool = True
    user_id: str
    full_name: str
    email: str | None
    is_admin: bool