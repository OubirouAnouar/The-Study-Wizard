from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, StringConstraints, field_validator


Role = Literal["ADMIN", "STUDENT"]


class Registration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    email: EmailStr
    password: SecretStr = Field(min_length=12, max_length=1024)

    @field_validator("password")
    @classmethod
    def nonblank_password(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("Mot de passe vide.")
        return value


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # Les comptes historiques du script local peuvent avoir un domaine de test.
    email: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    password: SecretStr = Field(min_length=1)


class Profile(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    user_id: UUID
    name: str | None
    email: str
    role: Role


class AccessToken(BaseModel):
    access_token: str
    token_type: Literal["Bearer"] = "Bearer"
    expires_in: int
    role: Role
