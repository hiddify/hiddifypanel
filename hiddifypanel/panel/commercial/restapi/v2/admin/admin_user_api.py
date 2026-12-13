from hiddifypanel.database import db
from hiddifypanel.models.quota_notice import quota_snapshot, record_quota_changes
from apiflask import abort
from flask.views import MethodView

from hiddifypanel import current_app as app
from hiddifypanel import g, hutils
from hiddifypanel.auth import login_required
from hiddifypanel.models import AdminMode, AdminUser, Role
from hiddifypanel.models.admin import acting_super

from . import admin_schema_for_caller, has_permission, validate_admin_write_payload
from .schema import AdminSchema, PatchAdminSchema, SuccessfulSchema


class AdminUserApi(MethodView):
    decorators = [login_required({Role.super_admin, Role.admin, Role.agent})]

    def _scoped_admin(self, uuid):
        admin = AdminUser.by_uuid(uuid)
        if not admin or not has_permission(admin):
            abort(404, "Admin not found")
        return admin

    @app.output(AdminSchema)
    def get(self, uuid):
        """Admin: Get an admin"""
        return admin_schema_for_caller(self._scoped_admin(uuid))

    @app.input(PatchAdminSchema, arg_name="data")
    @app.output(AdminSchema)
    def patch(self, uuid, data: PatchAdminSchema):
        """Admin: Update an admin"""
        admin = self._scoped_admin(uuid)

        # Only validate fields the client actually sent (exclude_unset), then merge.
        requested = validate_admin_write_payload(data.model_dump(exclude_unset=True), target=admin)
        payload = {}
        for field in AdminUser.__table__.columns.keys():
            if field in ["id", "parent_admin_id"]:
                continue
            if field in requested:
                payload[field] = requested[field]
            else:
                payload[field] = getattr(admin, field)
        # Only touch parent when the client sent it (avoids resetting parent to owner on unrelated patches).
        if "parent_admin_uuid" in requested:
            payload["parent_admin_uuid"] = requested["parent_admin_uuid"]
        quota_before = quota_snapshot(admin)
        parent_before = admin.parent_admin_id
        # Its traffic counter set to 0: the same usage reset as the Admins page (its whole traffic quota is free again)
        resetting = "current_usage_GB" in requested and requested["current_usage_GB"] == 0 and admin.mode != AdminMode.super_admin
        admin = AdminUser.add_or_update(False, old_uuid=uuid, **payload) or abort(502, "Unknown issue: Admin is not patched")
        by_super = acting_super()
        admin.note_quota_change(quota_before, by_super=by_super, whole=by_super and "parent_admin_uuid" in requested and admin.parent_admin_id != parent_before)
        if resetting:
            try:
                admin.reset_by_admin(by_super=by_super)
            except ValueError as e:
                abort(400, str(e))
        record_quota_changes(admin, quota_before, g.account)  # the agent sees what was raised or lowered
        db.session.commit()
        hutils.node.parent.notify_childs_users_changed()
        return admin_schema_for_caller(admin)

    @app.output(SuccessfulSchema)
    def delete(self, uuid):
        """Admin: Delete an admin"""
        admin = self._scoped_admin(uuid)
        admin.remove()
        hutils.node.parent.notify_childs_users_changed()
        return {"status": 200, "msg": "ok"}
