from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated, Any

from pydantic import BeforeValidator, Field, PlainSerializer

from hiddifypanel import hutils
from hiddifypanel.models import AdminMode, Lang, UserMode
from hiddifypanel.panel.commercial.restapi.v2.pydantic_schema import ApiModel


def _parse_uuid(value: Any) -> str:
    if value is None or not hutils.auth.is_uuid_valid(value):
        raise ValueError(f"Invalid uuid: {value!r}")
    try:
        return str(uuid.UUID(str(value)))
    except ValueError as e:
        raise ValueError(f"Invalid uuid: {value!r}") from e


def _parse_friendly_time(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    parsed = hutils.convert.json_to_time(value)
    if not isinstance(parsed, datetime):
        raise ValueError(f"Invalid datetime: {value!r}")
    return parsed


def _serialize_friendly_time(value: datetime) -> str | None:
    return hutils.convert.time_to_json(value)


def _parse_friendly_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    parsed = hutils.convert.json_to_date(value)
    if isinstance(parsed, datetime):
        return parsed.date()
    if isinstance(parsed, date):
        return parsed
    raise ValueError(f"Invalid date: {value!r}")


def _serialize_friendly_date(value: date) -> str | None:
    return hutils.convert.date_to_json(value)


FriendlyUUID = Annotated[str, BeforeValidator(_parse_uuid)]
FriendlyDateTime = Annotated[
    datetime,
    BeforeValidator(_parse_friendly_time),
    PlainSerializer(_serialize_friendly_time, when_used="json"),
]
FriendlyDate = Annotated[
    date,
    BeforeValidator(_parse_friendly_date),
    PlainSerializer(_serialize_friendly_date, when_used="json"),
]


class UserSchema(ApiModel):
    uuid: FriendlyUUID = Field(description="Unique identifier for the user")
    name: str = Field(description="Name of the user")
    usage_limit_GB: float | None = Field(default=None, description="The data usage limit for the user in gigabytes")
    package_days: int | None = Field(default=None, description="The number of days in the user's package")
    mode: UserMode | None = Field(default=None, description="The mode of the user's account, which dictates access level or type")
    last_online: FriendlyDateTime | None = Field(default=None, description="The last time the user was online, converted to a JSON-friendly format")
    last_modified_time: FriendlyDateTime | None = Field(default=None, description="The last time the user record was modified")
    start_date: FriendlyDate | None = Field(default=None, description="The start date of the user's package, in a JSON-friendly format")
    current_usage_GB: float | None = Field(default=None, description="The current data usage of the user in gigabytes")
    last_reset_time: FriendlyDateTime | None = Field(default=None, description="The last time the user's data usage was reset, in a JSON-friendly format")
    comment: str | None = Field(default=None, description="An optional comment about the user")
    added_by_uuid: FriendlyUUID | None = Field(default=None, description="UUID of the admin who added this user")
    telegram_id: int | None = Field(default=None, description="The Telegram ID associated with the user")
    ed25519_private_key: str | None = Field(default=None, description="If empty, it will be created automatically, The user's private key using the Ed25519 algorithm")
    ed25519_public_key: str | None = Field(default=None, description="If empty, it will be created automatically,The user's public key using the Ed25519 algorithm")
    wg_pk: str | None = Field(default=None, description="If empty, it will be created automatically, The user's WireGuard private key")
    wg_pub: str | None = Field(default=None, description="If empty, it will be created automatically, The user's WireGuard public key")
    wg_psk: str | None = Field(default=None, description="If empty, it will be created automatically, The user's WireGuard preshared key")
    lang: Lang | None = Field(default=None, description="The language of the user")
    enable: bool | None = Field(default=None, description="Whether the user is enabled or not")
    deleted: bool | None = Field(default=None, description="Whether the user is soft-deleted")
    is_active: bool | None = Field(default=None, description="Whether the user is active for using hiddify")
    preferred_outbound_slug: str | None = Field(default=None, description="Slug of the outbound all of the user's traffic leaves through (empty: automatic)")
    id: int | None = Field(default=None, description="never use it, only for better presentation")


class PostUserSchema(UserSchema):
    uuid: FriendlyUUID | None = Field(default=None, description="Unique identifier for the user")
    id: int | None = Field(default=None, exclude=True)


class PatchUserSchema(ApiModel):
    uuid: FriendlyUUID | None = Field(default=None, description="Unique identifier for the user")
    name: str | None = Field(default=None, description="Name of the user")
    usage_limit_GB: float | None = None
    package_days: int | None = None
    mode: UserMode | None = None
    last_online: FriendlyDateTime | None = None
    start_date: FriendlyDate | None = None
    current_usage_GB: float | None = None
    last_reset_time: FriendlyDateTime | None = None
    comment: str | None = None
    added_by_uuid: FriendlyUUID | None = None
    telegram_id: int | None = None
    ed25519_private_key: str | None = None
    ed25519_public_key: str | None = None
    wg_pk: str | None = None
    wg_pub: str | None = None
    wg_psk: str | None = None
    lang: Lang | None = None
    enable: bool | None = None
    is_active: bool | None = None


class AdminSchema(ApiModel):
    name: str = Field(description="The name of the admin")
    comment: str | None = Field(default=None, description="A comment related to the admin")
    uuid: FriendlyUUID | None = Field(default=None, description="The unique identifier for the admin")
    mode: AdminMode = Field(description="The role: agent (the old admin mode is stored as agent); the panel has one super_admin, its owner")
    can_add_admin: bool = Field(description="Whether the admin can add other admins")
    capabilities: dict[str, bool] | None = Field(default=None, description="Grantable actions for this admin (see admin_capabilities)")
    parent_admin_uuid: FriendlyUUID | None = Field(default=None, description="The unique identifier for the parent admin")
    telegram_id: int | None = Field(default=None, description="The Telegram ID associated with the admin")
    lang: Lang
    max_users: int | None = Field(default=None, description="The maximum number of users allowed")
    max_active_users: int | None = Field(default=None, description="The maximum number of active users allowed")
    max_online_users: int | None = Field(default=None, description="The maximum number of users online in the last 24 hours (empty: no limit)")
    max_total_usage_GB: float | None = Field(default=None, description="The traffic in GB all users of the admin and its sub-admins may use together (empty: no limit)")
    default_outbound_slug: str | None = Field(default=None, description="Slug of the outbound this admin's users leave through unless they choose another (empty: automatic)")
    usage_mode: UserMode | None = Field(default=None, description="How often the admin's used traffic goes back to zero")
    current_usage_GB: float | None = Field(default=None, description="Traffic in GB used by the admin's users and its sub-admins' users since the last reset")
    start_date: FriendlyDate | None = Field(default=None, description="Start of the reset periods (the first traffic)")
    last_reset_time: FriendlyDate | None = Field(default=None, description="The last time the admin's used traffic was reset")


class PatchAdminSchema(ApiModel):
    name: str | None = None
    comment: str | None = None
    uuid: FriendlyUUID | None = None
    mode: AdminMode | None = None
    can_add_admin: bool | None = None
    parent_admin_uuid: FriendlyUUID | None = None
    telegram_id: int | None = None
    lang: Lang | None = None
    max_users: int | None = None
    max_active_users: int | None = None
    max_online_users: int | None = None
    max_total_usage_GB: float | None = None
    usage_mode: UserMode | None = None
    current_usage_GB: float | None = None


class SuccessfulSchema(ApiModel):
    status: int | None = None
    msg: str | None = None
