from hiddifypanel.database import db
from hiddifypanel.models.quota_notice import record_quota_changes
from apiflask import abort
from flask.views import MethodView

from hiddifypanel import current_app as app
from hiddifypanel import g, hutils
from hiddifypanel.auth import login_required
from hiddifypanel.models import AdminUser
from hiddifypanel.models.admin import acting_super
from hiddifypanel.models.role import Role

from . import admin_schema_for_caller, assert_actor_can_create_admin, validate_admin_write_payload
from .schema import AdminSchema


class AdminUsersApi(MethodView):
    decorators = [login_required({Role.super_admin, Role.admin, Role.agent})]

    @app.output(list[AdminSchema])
    def get(self):
        """Admin: Get all admins"""
        admins = AdminUser.query.filter(AdminUser.id.in_(g.account.recursive_sub_admins_ids())).all() or abort(404, "You have no admin")
        return [admin_schema_for_caller(admin) for admin in admins]

    @app.input(AdminSchema, arg_name="data")
    @app.output(AdminSchema)
    def post(self, data: AdminSchema):
        """Admin: Create an admin"""
        assert_actor_can_create_admin()
        payload = validate_admin_write_payload(data.model_dump(exclude_none=True), target=None)
        if payload.get("uuid") and AdminUser.by_uuid(payload["uuid"]):
            abort(400, "The admin exists")

        if not payload.get("parent_admin_uuid"):
            payload["parent_admin_uuid"] = g.account.uuid

        admin = AdminUser.add_or_update(commit=False, **payload) or abort(502, "Unknown issue: Admin is not added")
        admin.note_quota_change(None, by_super=acting_super())
        db.session.flush()
        record_quota_changes(admin, None, g.account)  # the new agent sees what it was given
        db.session.commit()
        hutils.node.parent.notify_childs_users_changed()
        return admin_schema_for_caller(admin)
