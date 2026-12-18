from __future__ import annotations

from typing import Literal

from pydantic import Field

from hiddifypanel.panel.commercial.restapi.v2.parent.schema import PanelHostSchema
from hiddifypanel.panel.commercial.restapi.v2.pydantic_schema import ApiModel
from hiddifypanel.proxy_v3.config_builder.dump import CLIENT_CONFIG_FILES

CLIENT_CORES = tuple(core for core, _filename in CLIENT_CONFIG_FILES)
ClientCore = Literal["hiddify-core", "xray", "sublink", "clash", "singbox", "wireguard", "openvpn"]


class RegisterWithParentInputSchema(ApiModel):
    parent_panel: str = Field(description="The parent panel url")
    name: str = Field(description="The child's name in the parent panel")
    apikey: str = Field(description="The parent's apikey")
    parent_hosts: list[PanelHostSchema] | None = Field(default=None, description="The parent's domains, direct first: the node tries them in this order")


class ClientConfigsIn(ApiModel):
    core: ClientCore = Field(description=f"The client core to render, one of {list(CLIENT_CORES)}")
    user_uuid: str = Field(description="The uuid of the user to render the configs for")
    domains: list[str] = Field(
        description="Domain hostnames to render. Unknown names are ignored. An empty list yields no configs (never 'all domains').",
        default_factory=list,
    )
    user_agent: str = Field(default="", description="The client user agent, used to pick the template version")
    pretty: bool = Field(default=True, description="Indent the json based cores")
    raw: bool = Field(default=False, description="When true, return the config body only (no JSON envelope)")
    clean_ip_operator: list[str] = Field(
        default_factory=list,
        description="[short name, AS number] of the user's operator, for the clean IPs of CDN domains (the request comes from the parent, not the user)",
    )


class ClientConfigsOut(ApiModel):
    status: int = 200
    msg: str = "ok"
    config: str = ""
    user_uuid: str | None = None
    user_name: str | None = None
