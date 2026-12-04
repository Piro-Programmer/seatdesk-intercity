from pydantic import BaseModel, ConfigDict, Field, field_validator


class RegisterIn(BaseModel):
    # Plain str on purpose: EmailStr rejects the reserved .test domain used by the seed users.
    # No role field: every new user is a passenger.
    email: str = Field(min_length=3, max_length=255)
    password: str
    full_name: str = Field(min_length=1, max_length=100)

    @field_validator("password")
    @classmethod
    def password_length(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Password must be at least 8 characters")
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 bytes")
        return value


class LoginIn(BaseModel):
    email: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    """Public view of a user: password_hash is deliberately absent."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
