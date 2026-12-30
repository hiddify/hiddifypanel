from apiflask import APIBlueprint

from hiddifypanel import g
from hiddifypanel.models import AdminUser, User
from hiddifypanel.models.admin import AdminMode

bp = APIBlueprint("api_admin", __name__, url_prefix="/<proxy_path>/api/v2/admin/", enable_openapi=True)


def init_app(app):

    with app.app_context():
        from .admin_info_api import AdminInfoApi
        from .admin_log_api import AdminLogApi
        from .admin_user_api import AdminUserApi
        from .admin_users_api import AdminUsersApi
        from .dashboard_api import AdminDashboardApi, AdminDashboardDiskApi, AdminDashboardSpecsApi
        from .server_status_api import AdminServerStatusApi
        from .system_actions import AllConfigsApi, AllPublicPortsApi, DumpServerConfigsApi, ResetCacheApi, UpdateUserUsageApi

        bp.add_url_rule("/me/", view_func=AdminInfoApi)
        bp.add_url_rule("/server_status/", view_func=AdminServerStatusApi)
        bp.add_url_rule("/dashboard/", view_func=AdminDashboardApi)
        bp.add_url_rule("/dashboard/disk/", view_func=AdminDashboardDiskApi)
        bp.add_url_rule("/dashboard/specs/", view_func=AdminDashboardSpecsApi)
        from .panel_version_api import PanelChangesApi, PanelVersionApi

        bp.add_url_rule("/panel-version/", view_func=PanelVersionApi)
        bp.add_url_rule("/panel-version/changes/", view_func=PanelChangesApi)
        bp.add_url_rule("/admin_user/<uuid:uuid>/", view_func=AdminUserApi)
        bp.add_url_rule("/admin_user/", view_func=AdminUsersApi)

        from .admins_api import AdminResetPasswordApi, AdminsTreeApi, AdminTreeItemApi, MyAdminAccountApi, MyAdminAliasApi, MyAdminLanguageApi, MyAdminOutboundApi, MyAdminUsersLayoutApi, MyAdminConfigsApi, MyAdminOverridesApi, MyAdminPasswordApi, MyQuotaNoticesApi

        bp.add_url_rule("/admins/", view_func=AdminsTreeApi)
        bp.add_url_rule("/admins/me/", view_func=MyAdminAccountApi)
        bp.add_url_rule("/admins/me/quota-notices/", view_func=MyQuotaNoticesApi)
        bp.add_url_rule("/admins/me/password/", view_func=MyAdminPasswordApi)
        bp.add_url_rule("/admins/me/additional-configs/", view_func=MyAdminConfigsApi)
        bp.add_url_rule("/admins/me/override-settings/", view_func=MyAdminOverridesApi)
        bp.add_url_rule("/admins/me/alias/", view_func=MyAdminAliasApi)
        bp.add_url_rule("/admins/me/language/", view_func=MyAdminLanguageApi)
        bp.add_url_rule("/admins/me/users-layout/", view_func=MyAdminUsersLayoutApi)
        bp.add_url_rule("/admins/me/default-outbound/", view_func=MyAdminOutboundApi)
        from .passkeys_api import MyPasskeyItemApi, MyPasskeyOptionsApi, MyPasskeysApi, MyPasskeyTourApi

        bp.add_url_rule("/admins/me/passkeys/", view_func=MyPasskeysApi)
        bp.add_url_rule("/admins/me/passkeys/options/", view_func=MyPasskeyOptionsApi)
        bp.add_url_rule("/admins/me/passkeys/tour/", view_func=MyPasskeyTourApi)
        bp.add_url_rule("/admins/me/passkeys/<int:passkey_id>/", view_func=MyPasskeyItemApi)
        bp.add_url_rule("/admins/<uuid:uuid>/", view_func=AdminTreeItemApi)
        bp.add_url_rule("/admins/<uuid:uuid>/reset-password/", view_func=AdminResetPasswordApi)

        bp.add_url_rule("/log/", view_func=AdminLogApi)
        bp.add_url_rule("/update_user_usage/", view_func=UpdateUserUsageApi)
        bp.add_url_rule("/all-configs/", view_func=AllConfigsApi)
        bp.add_url_rule("/dump-server-configs/", view_func=DumpServerConfigsApi)
        bp.add_url_rule("/reset-cache/", view_func=ResetCacheApi)

        from .protocols_api import ProtocolSwitchesApi

        bp.add_url_rule("/protocols/", view_func=ProtocolSwitchesApi)

        from .config_tester_api import ConfigTesterApi, ConfigTesterAppsApi, ConfigTesterDisableApi, ConfigTesterJobApi, ConfigTesterProxiesApi, ConfigTesterRestoreApi, ConfigTesterUserLinkApi

        bp.add_url_rule("/config-tester/", view_func=ConfigTesterApi, methods=["POST"])
        bp.add_url_rule("/config-tester/apps/", view_func=ConfigTesterAppsApi, methods=["GET"])
        bp.add_url_rule("/config-tester/user-link/", view_func=ConfigTesterUserLinkApi, methods=["GET"])
        bp.add_url_rule("/config-tester/proxies/", view_func=ConfigTesterProxiesApi, methods=["GET", "POST"])
        bp.add_url_rule("/config-tester/proxies/disable/", view_func=ConfigTesterDisableApi, methods=["POST"])
        bp.add_url_rule("/config-tester/proxies/restore/", view_func=ConfigTesterRestoreApi, methods=["POST"])
        bp.add_url_rule("/config-tester/<string:job_id>/", view_func=ConfigTesterJobApi, methods=["GET", "DELETE"])

        from hiddifypanel.proxy_v3.outbounds import subscribe_events as subscribe_outbound_events

        from .outbounds_api import OutboundApi, OutboundDefaultApi, OutboundOrderApi, OutboundResetApi, OutboundsApi, OutboundWarpTermsApi

        bp.add_url_rule("/outbounds/", view_func=OutboundsApi)
        bp.add_url_rule("/outbounds/warp-terms/", view_func=OutboundWarpTermsApi)
        bp.add_url_rule("/outbounds/order/", view_func=OutboundOrderApi)
        bp.add_url_rule("/outbounds/<int:outbound_id>/", view_func=OutboundApi)
        bp.add_url_rule("/outbounds/<int:outbound_id>/default/", view_func=OutboundDefaultApi)
        bp.add_url_rule("/outbounds/<int:outbound_id>/reset/", view_func=OutboundResetApi)
        # Settings → WARP mode "all"/"custom" keeps the default outbound in step.
        subscribe_outbound_events()

        from hiddifypanel.panel.fake_proxy_domains import subscribe_events as subscribe_fake_proxy_events

        # Telegram / ShadowTLS / SS FakeTLS fake domain settings <-> their domain rows.
        subscribe_fake_proxy_events()

        from .settings_api import SettingsApi, SettingsWarpFollowParentApi

        bp.add_url_rule("/settings/", view_func=SettingsApi)
        bp.add_url_rule("/settings/warp-follow-parent/", view_func=SettingsWarpFollowParentApi)

        from .quick_setup_api import QuickSetupApi, QuickSetupDetectApi, QuickSetupDomainsApi, QuickSetupFinishApi, QuickSetupLanguageApi, QuickSetupPasswordApi

        bp.add_url_rule("/quick-setup/", view_func=QuickSetupApi)
        bp.add_url_rule("/quick-setup/language/", view_func=QuickSetupLanguageApi)
        bp.add_url_rule("/quick-setup/password/", view_func=QuickSetupPasswordApi)
        bp.add_url_rule("/quick-setup/detect/", view_func=QuickSetupDetectApi)
        bp.add_url_rule("/quick-setup/domains/", view_func=QuickSetupDomainsApi)
        bp.add_url_rule("/quick-setup/finish/", view_func=QuickSetupFinishApi)

        from .nodes_api import NodeApi, NodeIcmpPingApi, NodeIpInfoApi, NodeJobApi, NodeOsApi, NodePingApi, NodeProblemsApi, NodesApi, NodeSyncApi, NodeSyncReportApi

        bp.add_url_rule("/nodes/", view_func=NodesApi)
        bp.add_url_rule("/nodes/jobs/<string:job_id>/", view_func=NodeJobApi)
        bp.add_url_rule("/nodes/problems/", view_func=NodeProblemsApi)
        bp.add_url_rule("/nodes/<int:node_id>/", view_func=NodeApi)
        bp.add_url_rule("/nodes/<int:node_id>/ping/", view_func=NodePingApi)
        bp.add_url_rule("/nodes/<int:node_id>/os/", view_func=NodeOsApi)
        bp.add_url_rule("/nodes/<int:node_id>/ip-info/", view_func=NodeIpInfoApi)
        bp.add_url_rule("/nodes/<int:node_id>/icmp/", view_func=NodeIcmpPingApi)
        bp.add_url_rule("/nodes/<int:node_id>/sync/", view_func=NodeSyncApi)
        bp.add_url_rule("/nodes/<int:node_id>/sync-status/", view_func=NodeSyncReportApi)

        from .node_sync_status_api import NodeSyncStatusApi

        bp.add_url_rule("/node/sync-status/", view_func=NodeSyncStatusApi)

        bp.add_url_rule("/all-public-port/", view_func=AllPublicPortsApi)

        from .user_api import UserApi
        from .users_api import UsersApi

        bp.add_url_rule("/user/<uuid:uuid>/", view_func=UserApi)

        bp.add_url_rule("/user/", view_func=UsersApi)

        from .users_page_api import UserPageApi, UsersBulkApi, UsersBulkCreateApi, UsersPageApi

        from .tags_api import TagApi, TagAssignApi, TagsApi

        bp.add_url_rule("/tags/", view_func=TagsApi)
        bp.add_url_rule("/tags/assign/", view_func=TagAssignApi)
        bp.add_url_rule("/tags/<int:tag_id>/", view_func=TagApi)
        from .inbox_api import ConversationApi, FreeAnswerApi, FreePackageApi, InboxApi, InboxCountsApi

        bp.add_url_rule("/inbox/", view_func=InboxApi)
        bp.add_url_rule("/inbox/counts/", view_func=InboxCountsApi)
        bp.add_url_rule("/inbox/free-test/", view_func=FreePackageApi)
        bp.add_url_rule("/inbox/<int:conversation_id>/", view_func=ConversationApi)
        bp.add_url_rule("/inbox/<int:conversation_id>/free/", view_func=FreeAnswerApi)
        bp.add_url_rule("/users/", view_func=UsersPageApi)
        bp.add_url_rule("/users/bulk/", view_func=UsersBulkApi)
        bp.add_url_rule("/users/bulk-create/", view_func=UsersBulkCreateApi)
        bp.add_url_rule("/users/<uuid:uuid>/", view_func=UserPageApi)

        from hiddifypanel.proxy_v3.api.custom_proxy_api import (
            CustomProxiesApi,
            CustomProxyApi,
            CustomProxyDuplicateApi,
            CustomProxyEnableApi,
            CustomProxyExportApi,
            CustomProxyGenerateBundleApi,
            CustomProxyGenerateExampleApi,
            CustomProxyGenerateExampleByIdApi,
            CustomProxyImportApi,
            CustomProxyMetaApi,
            CustomProxyStarterApi,
            CustomProxyPreviewApi,
            CustomProxyResetAllApi,
            CustomProxyValidateApi,
            CustomProxyValidateByIdApi,
        )
        from hiddifypanel.proxy_v3.api.proxy_base_config_api import (
            ProxyBaseConfigApi,
            ProxyBaseConfigDuplicateApi,
            ProxyBaseConfigExportApi,
            ProxyBaseConfigImportApi,
            ProxyBaseConfigMetaApi,
            ProxyBaseConfigPreviewApi,
            ProxyBaseConfigsApi,
            ProxyBaseConfigValidateApi,
        )
        from hiddifypanel.proxy_v3.api.proxy_template_api import ProxyTemplateApi, ProxyTemplateDuplicateApi, ProxyTemplatesApi
        from hiddifypanel.proxy_v3.api.template_variables_api import TemplateVariablesApi

        from .domain_api import DomainsOptionsApi, DomainsQuickAddApi

        bp.add_url_rule("/custom-proxies/", view_func=CustomProxiesApi)
        bp.add_url_rule("/custom-proxies/meta/", view_func=CustomProxyMetaApi)
        bp.add_url_rule("/custom-proxies/starter/", view_func=CustomProxyStarterApi)
        bp.add_url_rule("/custom-proxies/validate/", view_func=CustomProxyValidateApi)
        bp.add_url_rule("/custom-proxies/preview/", view_func=CustomProxyPreviewApi)
        bp.add_url_rule("/custom-proxies/generate-example/", view_func=CustomProxyGenerateExampleApi)
        bp.add_url_rule("/custom-proxies/generate-bundle/", view_func=CustomProxyGenerateBundleApi)
        bp.add_url_rule("/custom-proxies/reset-all/", view_func=CustomProxyResetAllApi)
        bp.add_url_rule("/custom-proxies/export/", view_func=CustomProxyExportApi)
        bp.add_url_rule("/custom-proxies/import/", view_func=CustomProxyImportApi)
        bp.add_url_rule("/custom-proxies/<int:proxy_id>/", view_func=CustomProxyApi)
        bp.add_url_rule("/custom-proxies/<int:proxy_id>/enable/", view_func=CustomProxyEnableApi)
        bp.add_url_rule("/custom-proxies/<int:proxy_id>/duplicate/", view_func=CustomProxyDuplicateApi)
        bp.add_url_rule("/custom-proxies/<int:proxy_id>/validate/", view_func=CustomProxyValidateByIdApi)
        bp.add_url_rule("/custom-proxies/<int:proxy_id>/generate-example/", view_func=CustomProxyGenerateExampleByIdApi)
        bp.add_url_rule("/proxy-templates/", view_func=ProxyTemplatesApi)
        bp.add_url_rule("/proxy-templates/<int:template_id>/", view_func=ProxyTemplateApi)
        bp.add_url_rule("/proxy-templates/<int:template_id>/duplicate/", view_func=ProxyTemplateDuplicateApi)
        bp.add_url_rule("/proxy-base-configs/meta/", view_func=ProxyBaseConfigMetaApi)
        bp.add_url_rule("/proxy-base-configs/validate/", view_func=ProxyBaseConfigValidateApi)
        bp.add_url_rule("/proxy-base-configs/preview/", view_func=ProxyBaseConfigPreviewApi)
        bp.add_url_rule("/proxy-base-configs/export/", view_func=ProxyBaseConfigExportApi)
        bp.add_url_rule("/proxy-base-configs/import/", view_func=ProxyBaseConfigImportApi)
        bp.add_url_rule("/proxy-base-configs/", view_func=ProxyBaseConfigsApi)
        bp.add_url_rule("/proxy-base-configs/<int:config_id>/", view_func=ProxyBaseConfigApi)
        bp.add_url_rule("/proxy-base-configs/<int:config_id>/duplicate/", view_func=ProxyBaseConfigDuplicateApi)
        bp.add_url_rule("/template-variables/", view_func=TemplateVariablesApi)
        bp.add_url_rule("/domains/options/", view_func=DomainsOptionsApi)
        bp.add_url_rule("/domains/", view_func=DomainsQuickAddApi)

        from .apply_api import ApplyActionApi, ApplyApi, ApplyLogApi, ApplyLogClearApi, ApplyLogDownloadApi, ApplyLogsClearApi, ApplyLogTelegramApi

        bp.add_url_rule("/apply/", view_func=ApplyApi)
        bp.add_url_rule("/apply/log/", view_func=ApplyLogApi)
        bp.add_url_rule("/apply/logs/<string:name>/download/", view_func=ApplyLogDownloadApi)
        bp.add_url_rule("/apply/logs/<string:name>/telegram/", view_func=ApplyLogTelegramApi, methods=["POST"])
        bp.add_url_rule("/apply/logs/clear/", view_func=ApplyLogsClearApi, methods=["POST"])
        bp.add_url_rule("/apply/logs/<string:name>/", view_func=ApplyLogClearApi, methods=["DELETE"])
        bp.add_url_rule("/apply/<string:action>/", view_func=ApplyActionApi, methods=["POST"])

        from .backup_api import BackupApi, BackupDownloadApi, BackupFileApi, BackupFilesApi, BackupRestoreApi, BackupRestoreRunApi, BackupTelegramApi

        bp.add_url_rule("/backup/", view_func=BackupApi)
        bp.add_url_rule("/backup/download/", view_func=BackupDownloadApi)
        bp.add_url_rule("/backup/files/", view_func=BackupFilesApi)
        bp.add_url_rule("/backup/telegram/", view_func=BackupTelegramApi)
        bp.add_url_rule("/backup/files/<string:name>/", view_func=BackupFileApi)
        bp.add_url_rule("/backup/restore/", view_func=BackupRestoreApi)
        bp.add_url_rule("/backup/restore/run/", view_func=BackupRestoreRunApi, methods=["POST"])

        from .domains_page_api import DomainsPageApi, DomainsPageCertificateApi, DomainsPageDetectApi, DomainsPageDnsApi, DomainsPageIpsApi, DomainsPageItemApi, DomainsPageOptionsApi, DomainsPageOrderApi, DomainsPagePortCheckApi, DomainsPageProblemsApi

        from .config_health_api import ConfigHealthApi, ConfigHealthDisableApi, ConfigHealthRestoreApi

        bp.add_url_rule("/config-health/", view_func=ConfigHealthApi)
        bp.add_url_rule("/config-health/disable/", view_func=ConfigHealthDisableApi)
        bp.add_url_rule("/config-health/restore/", view_func=ConfigHealthRestoreApi)
        from .clean_ip_api import AsnNamesApi, CleanIpNetworkApi, CleanIpProbeApi, SniCandidatesApi, CleanIpReportApi, CleanIpScriptApi, CleanIpTokenApi, CleanIpTokenStatusApi, RealitySniApi, RealitySniSwitchApi

        bp.add_url_rule("/clean-ip/reality/", view_func=RealitySniApi)
        bp.add_url_rule("/clean-ip/sni-candidates/", view_func=SniCandidatesApi)
        bp.add_url_rule("/clean-ip/reality/<int:domain_id>/switch/", view_func=RealitySniSwitchApi)

        bp.add_url_rule("/clean-ip/network/", view_func=CleanIpNetworkApi)
        bp.add_url_rule("/clean-ip/asn-names/", view_func=AsnNamesApi)
        bp.add_url_rule("/clean-ip/token/", view_func=CleanIpTokenApi)
        bp.add_url_rule("/clean-ip/token/<token>/", view_func=CleanIpTokenStatusApi)
        bp.add_url_rule("/clean-ip/run/<token>/script.py", view_func=CleanIpScriptApi)
        bp.add_url_rule("/clean-ip/run/<token>/report/", view_func=CleanIpReportApi)
        bp.add_url_rule("/clean-ip/run/<token>/probe/", view_func=CleanIpProbeApi)
        bp.add_url_rule("/domains-page/", view_func=DomainsPageApi)
        bp.add_url_rule("/domains-page/order/", view_func=DomainsPageOrderApi)
        bp.add_url_rule("/domains-page/problems/", view_func=DomainsPageProblemsApi)
        bp.add_url_rule("/domains-page/dns/", view_func=DomainsPageDnsApi)
        bp.add_url_rule("/domains-page/options/", view_func=DomainsPageOptionsApi)
        bp.add_url_rule("/domains-page/detect/", view_func=DomainsPageDetectApi)
        bp.add_url_rule("/domains-page/port-check/", view_func=DomainsPagePortCheckApi)
        bp.add_url_rule("/domains-page/<int:domain_id>/", view_func=DomainsPageItemApi)
        bp.add_url_rule("/domains-page/<int:domain_id>/ips/", view_func=DomainsPageIpsApi)
        bp.add_url_rule("/domains-page/<int:domain_id>/certificate/", view_func=DomainsPageCertificateApi)

        from .server_ip_api import (
            DomainHealthCheckApi,
            ServerIpApi,
            ServerIpHealthCheckApi,
            ServerIpsApi,
        )

        from .telegram_bot_api import TelegramBotApi, TelegramBotIconsApi, TelegramBotPhotoApi, TelegramBotTestApi, TelegramBotWebhookApi

        bp.add_url_rule("/telegram-bot/", view_func=TelegramBotApi)
        bp.add_url_rule("/telegram-bot/photo/", view_func=TelegramBotPhotoApi)
        bp.add_url_rule("/telegram-bot/test/", view_func=TelegramBotTestApi)
        bp.add_url_rule("/telegram-bot/webhook/", view_func=TelegramBotWebhookApi)
        bp.add_url_rule("/telegram-bot/icons/", view_func=TelegramBotIconsApi)

        from .broadcast_api import BroadcastApi, BroadcastJobApi, BroadcastPreviewApi, BroadcastRecipientsApi, BroadcastSelectionApi

        bp.add_url_rule("/broadcast/", view_func=BroadcastApi)
        bp.add_url_rule("/broadcast/recipients/", view_func=BroadcastRecipientsApi)
        bp.add_url_rule("/broadcast/preview/", view_func=BroadcastPreviewApi)
        bp.add_url_rule("/broadcast/selection/", view_func=BroadcastSelectionApi)
        bp.add_url_rule("/broadcast/<string:job_id>/", view_func=BroadcastJobApi)
        bp.add_url_rule("/server-ips/", view_func=ServerIpsApi)
        bp.add_url_rule("/server-ips/<int:ip_id>/", view_func=ServerIpApi)
        bp.add_url_rule("/server-ips/<int:ip_id>/health-check/", view_func=ServerIpHealthCheckApi)
        bp.add_url_rule("/domains/<int:domain_id>/health-check/", view_func=DomainHealthCheckApi)

    app.register_blueprint(bp)


def has_permission(model) -> bool:
    """Whether the signed-in admin may access this user/admin — same tree as the list APIs.

    AdminUser: id in ``recursive_sub_admins_ids()`` (self + descendants).
    User: ``added_by`` in that set and not soft-deleted.
    Out-of-tree records must look missing (callers should abort 404), never leak via 403.
    """
    actor = g.account
    if actor is None:
        return False
    if getattr(actor, "uuid", None) == AdminUser.get_super_admin_uuid():
        return True
    allowed = set(actor.recursive_sub_admins_ids())
    if isinstance(model, AdminUser):
        return model.id in allowed
    if isinstance(model, User):
        if getattr(model, "deleted", False):
            return False
        return model.added_by in allowed
    return False


_ADMIN_MODE_RANK = {
    AdminMode.agent: 1,
    AdminMode.admin: 2,
    AdminMode.super_admin: 3,
}


def _as_admin_mode(value) -> AdminMode:
    if isinstance(value, AdminMode):
        return value
    return AdminMode(str(value))


def assert_actor_can_create_admin() -> None:
    """POST /admin_user/ — only admins with the add_sub_admins capability."""
    from apiflask import abort

    from hiddifypanel import admin_capabilities as caps

    actor = g.account
    if actor is None or not hasattr(actor, "mode"):
        abort(403, "Admin account required")
    if caps.has(actor, caps.ADD_SUB_ADMINS):
        return
    abort(403, "You don't have permission to create admins")


#: An admin's own limits and usage: never changed by the admin itself.
_ADMIN_LIMIT_FIELDS = ("max_users", "max_active_users", "max_online_users", "max_total_usage_GB", "usage_mode", "current_usage_GB")


def admin_schema_for_caller(admin: AdminUser):
    """``admin.to_schema()`` as the signed-in admin may see it: an admin's UUID is its API key, so a parent outside
    the caller's own subtree (e.g. the caller's own parent) is never shown."""
    schema = admin.to_schema()
    actor = g.account
    if _as_admin_mode(actor.mode) != AdminMode.super_admin and admin.parent_admin_id not in actor.recursive_sub_admins_ids():
        schema.parent_admin_uuid = None
    return schema


def validate_admin_write_payload(payload: dict, *, target: AdminUser | None = None) -> dict:
    """Reject privilege escalation on admin create/update payloads.

    - Assigned ``mode`` must not exceed the caller's mode; nobody becomes a second super admin, and the old
      ``admin`` mode is stored as ``agent``.
    - Capabilities / ``can_add_admin``: cannot change your own; cannot grant what you lack.
    - Non-super callers create/update others under themselves; self-patches never
      rewrite ``parent_admin_uuid`` (that would make the admin its own parent).
    """
    from apiflask import abort

    from hiddifypanel import admin_capabilities as caps

    actor = g.account
    if actor is None or not hasattr(actor, "mode"):
        abort(403, "Admin account required")

    actor_mode = _as_admin_mode(actor.mode)
    actor_rank = _ADMIN_MODE_RANK[actor_mode]
    out = dict(payload)
    self_target = target is not None and getattr(target, "id", None) == getattr(actor, "id", None)

    if self_target:
        if "mode" in out and out["mode"] is not None and _as_admin_mode(out["mode"]) != _as_admin_mode(target.mode):
            abort(403, "Cannot change your own mode")
        if "can_add_admin" in out and out["can_add_admin"] is not None and bool(out["can_add_admin"]) != bool(target.can_add_admin):
            abort(403, "Cannot change your own can_add_admin")
        if "capabilities" in out and out["capabilities"] is not None:
            abort(403, "Cannot change your own capabilities")
        out.pop("parent_admin_uuid", None)
        if actor_mode != AdminMode.super_admin and any(out.get(key) is not None for key in _ADMIN_LIMIT_FIELDS):
            abort(403, "Cannot change your own limits or usage")

    if "default_outbound_slug" in out and out["default_outbound_slug"] is not None:
        caps.require(caps.OVERRIDE_PREFERRED_OUTBOUND)


    if "mode" in out and out["mode"] is not None:
        # One Super Admin (the owner); everyone else is an agent ("admin" is an old name for it).
        requested = _as_admin_mode(out["mode"])
        if requested == AdminMode.admin:
            requested = AdminMode.agent
        if _ADMIN_MODE_RANK[requested] > actor_rank:
            abort(403, "Cannot assign a mode higher than your own")
        if requested == AdminMode.super_admin and not (self_target and actor_mode == AdminMode.super_admin):
            abort(403, "The panel has one super admin; other admins are agents")
        out["mode"] = requested

    if "capabilities" in out or "can_add_admin" in out:
        proposed = dict(out.get("capabilities") or {})
        if "can_add_admin" in out and out["can_add_admin"] is not None and caps.ADD_SUB_ADMINS not in proposed:
            proposed[caps.ADD_SUB_ADMINS] = bool(out["can_add_admin"])
        merged = caps.merge_for_actor(actor, proposed, existing=None if target is None else caps.own(target), creating=target is None)
        out["capabilities"] = merged
        out["can_add_admin"] = caps.sync_can_add_admin(merged)

    if actor_mode != AdminMode.super_admin:
        if self_target:
            # Keep the existing parent; never set parent_admin_uuid to the actor's own UUID.
            out.pop("parent_admin_uuid", None)
        elif target is None:
            out["parent_admin_uuid"] = actor.uuid  # a new admin goes under the caller
        elif out.get("parent_admin_uuid"):
            # A move: only under the caller or one of its own sub-admins, never under the admin itself or below it
            new_parent = AdminUser.by_uuid(str(out["parent_admin_uuid"]), create=False)
            if new_parent is None or new_parent.id not in actor.recursive_sub_admins_ids():
                abort(403, "The parent must be you or one of your sub-admins")
            if new_parent.id in target.recursive_sub_admins_ids():
                abort(400, "An admin can not be moved under itself or its sub-admins")
        else:
            out.pop("parent_admin_uuid", None)  # an edit keeps the parent (a sub-sub-admin stays where it is)

    # max_online_users is not a quota (never enforced): only never above the caller's own (0 = no limit)
    if actor_mode != AdminMode.super_admin and not self_target:
        value, mine = out.get("max_online_users"), getattr(actor, "max_online_users", None)
        if value is not None and mine and (value == 0 or value > mine):
            abort(400, f"max_online_users can be at most {mine:g} (your own limit)")

    # Quotas (users, active users, traffic) leave the parent's at once: they must fit what it has left, and an
    # existing sub-admin's can not go below what it already uses (as the Admins page).
    # The super admin has no limits: what it raises is the agent's gift (AdminUser.note_quota_change): only the rest
    # must fit what the parent has left.
    if not self_target and _as_admin_mode(out.get("mode") or getattr(target, "mode", None) or AdminMode.agent) != AdminMode.super_admin:
        parent_uuid = out.get("parent_admin_uuid")
        parent = AdminUser.by_uuid(parent_uuid, create=False) if parent_uuid else (target.parent_admin if target is not None else actor)
        if parent is not None and (target is None or target.parent_admin_id != parent.id) and (problem := AdminUser.placing_problem(parent)):
            abort(400, problem)
        moved = target is not None and parent is not None and target.parent_admin_id != parent.id
        if parent is not None:
            for key in AdminUser.QUOTA_KEYS:
                if not (target is None or moved or out.get(key) is not None):
                    continue
                value = out.get(key) if out.get(key) is not None else (getattr(target, key) if target is not None else None)
                if value is None and key != "max_total_usage_GB":
                    value = AdminUser.__table__.c[key].default.arg  # what a new row gets
                by_super = actor_mode == AdminMode.super_admin
                gift = AdminUser.gift_if(target, key, value, by_super=by_super, moved=moved)
                if problem := parent.sub_quota_problem(key, value, child=target, gift=gift, by_super=by_super):
                    abort(400, problem)

    return out


def resolve_added_by_uuid(requested_uuid: str | None) -> str:
    """Restrict added_by_uuid to the caller (or a sub-admin). Never invent admins."""
    from apiflask import abort

    actor = g.account
    if actor is None:
        abort(403, "Admin account required")
    if not requested_uuid:
        return actor.uuid
    target = AdminUser.by_uuid(requested_uuid, create=False)
    if not target:
        abort(400, "Invalid added_by_uuid")
    if getattr(actor, "mode", None) == AdminMode.super_admin:
        return requested_uuid
    allowed = set(actor.recursive_sub_admins_ids())
    if target.id not in allowed:
        abort(403, "Cannot assign added_by_uuid outside your admins")
    return requested_uuid
