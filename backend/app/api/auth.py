from ipaddress import ip_address
import re
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.services.auth import AuthService, unauthorized

router = APIRouter(prefix="/api/auth")
Proof = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{43}$")]
SignupBinding = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
Password = Annotated[str, Field(min_length=1, max_length=256)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class Address(Input):
    email: EmailStr

    @field_validator("email", mode="before")
    @classmethod
    def normalize(cls, value):
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("email")
    @classmethod
    def email_limit(cls, value):
        if len(value) > 254:
            raise ValueError("Email is too long.")
        return value.lower()


class Login(Address):
    password: Password


class NewPassword(Input):
    password: Password

    @field_validator("password")
    @classmethod
    def password_policy(cls, value):
        if len(value) < 8 or len(value.encode()) > 72 or not re.search("[A-Za-z]", value) or not re.search("[0-9]", value):
            raise ValueError("Use eight or more characters including a letter and digit, within 72 UTF-8 bytes.")
        return value


class Profile(Input):
    fullName: Annotated[str, Field(min_length=1, max_length=120)]

    @field_validator("fullName", mode="before")
    @classmethod
    def name_policy(cls, value):
        if isinstance(value, str):
            if any(ord(char) < 32 or ord(char) == 127 for char in value.strip()):
                raise ValueError("Enter a name on one line.")
            return value.strip()
        return value


class Registration(Address, NewPassword, Profile):
    binding: SignupBinding | None = None


class RegistrationReceipt(BaseModel):
    binding: SignupBinding | None = None
    maxAge: int | None = None


class Credential(Input):
    credential: Proof


class Confirmation(Input):
    token: Proof
    purpose: Literal["email", "recovery"]
    binding: SignupBinding | None = None


class Resend(Address):
    binding: SignupBinding | None = None


class Reset(Credential, NewPassword):
    pass


async def service(request: Request):
    app = request.app.state
    async with app.sessions() as db:
        yield AuthService(db, app.settings, app.mailer, app.clock, app.dummy_hash)


Auth = Annotated[AuthService, Depends(service)]


def source(client: Annotated[str, Header(alias="X-ASPIRE-Client")] = ""):
    try:
        return str(ip_address(client))
    except ValueError:
        return "unknown"


def bearer(authorization: Annotated[str, Header()] = ""):
    kind, _, token = authorization.partition(" ")
    if kind.lower() != "bearer" or not token or len(token) > 2048:
        raise unauthorized()
    return token


Client = Annotated[str, Depends(source)]
Bearer = Annotated[str, Depends(bearer)]


@router.post("/register", status_code=201, response_model=RegistrationReceipt, response_model_exclude_none=True)
async def register(data: Registration, auth: Auth, client: Client):
    return await auth.send_link(data.email, "email", client, registration=data, binding=data.binding)


@router.post("/login")
async def login(data: Login, auth: Auth, client: Client):
    return await auth.login(data.email, data.password, client)


@router.post("/resend")
async def resend(data: Resend, auth: Auth, client: Client):
    await auth.send_link(data.email, "email", client, binding=data.binding)
    return {}


@router.post("/forgot-password")
async def forgot_password(data: Address, auth: Auth, client: Client):
    await auth.send_link(data.email, "recovery", client)
    return {}


@router.post("/confirm-link")
async def confirm_link(data: Confirmation, auth: Auth):
    return await auth.confirm(data.token, data.purpose, data.binding)


@router.post("/recovery")
async def recovery(data: Credential, auth: Auth):
    return await auth.recovery(data.credential)


@router.post("/reset-password")
async def reset_password(data: Reset, auth: Auth):
    await auth.reset(data.credential, data.password)
    return {}


@router.post("/exchange")
async def exchange(data: Credential, auth: Auth):
    return await auth.exchange(data.credential)


@router.get("/me")
async def current_user(auth: Auth, token: Bearer):
    return await auth.protected(token)


@router.post("/profile")
async def profile(data: Profile, auth: Auth, token: Bearer):
    return await auth.protected(token, "profile", data.fullName)


@router.post("/activity")
async def activity(auth: Auth, token: Bearer):
    return await auth.protected(token, "activity")


@router.post("/logout")
async def logout(data: Credential, auth: Auth):
    await auth.logout(data.credential)
    return {}
