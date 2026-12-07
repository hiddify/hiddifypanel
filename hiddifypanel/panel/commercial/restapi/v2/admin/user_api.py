from apiflask import abort
from flask.views import MethodView

from hiddifypanel import current_app as app
from hiddifypanel import g, hutils
from hiddifypanel.auth import login_required
from hiddifypanel.drivers import user_driver
from hiddifypanel.database import db
from hiddifypanel.models import AdminUser, Role, User
from hiddifypanel.models.user import ONE_GIG

from . import has_permission, resolve_added_by_uuid
from .users_page_api import require_given_traffic
from .schema import PatchUserSchema, SuccessfulSchema, UserSchema


class UserApi(MethodView):
    decorators = [login_required({Role.super_admin, Role.admin, Role.agent})]

    def _scoped_user(self, uuid):
        user = User.by_uuid(uuid)
        if not user or not has_permission(user):
            abort(404, "User not found")
        return user

    @app.output(UserSchema)
    def get(self, uuid):
        """User: Get details of a user"""
        return self._scoped_user(uuid).to_schema()

    @app.input(PatchUserSchema, arg_name="data")
    @app.output(UserSchema)
    def patch(self, uuid, data: PatchUserSchema):
        """User: Update a user"""
        user = self._scoped_user(uuid)

        payload = data.model_dump(exclude_unset=True)
        if "added_by_uuid" in payload:
            payload["added_by_uuid"] = resolve_added_by_uuid(payload.get("added_by_uuid"))
        # More data given out (a higher limit, usage wiped, a move to another sub-admin): within the admins' traffic
        old_limit, old_usage, old_owner_id = user.usage_limit or 0, user.current_usage or 0, user.added_by
        new_owner = AdminUser.by_uuid(payload["added_by_uuid"]) if payload.get("added_by_uuid") else None
        new_limit = int(payload["usage_limit_GB"] * ONE_GIG) if payload.get("usage_limit_GB") is not None else old_limit
        new_usage = int(payload["current_usage_GB"] * ONE_GIG) if payload.get("current_usage_GB") is not None else old_usage
        wiped = max(0, old_usage - new_usage)
        # Turning it on needs its (new) owner's active-user quota; a move needs the new owner's quotas
        turning_on = bool(payload.get("enable")) and not user.enable
        if turning_on and not AdminUser.can_turn_on(user, new_owner):
            abort(400, "Active user limit reached: disable another user or raise max active users")
        if new_owner and new_owner.id != old_owner_id:
            active = user.is_active or turning_on
            if problem := AdminUser.move_problem(user, old_owner_id, new_owner.id, active=active and not turning_on):
                abort(400, problem)
        require_given_traffic(old_owner_id, new_owner.id if new_owner else old_owner_id, old_limit, new_limit, user.reset_cost(wiped), user.quota_free_traffic or 0)
        # The wiped usage stays given out by the owner it was checked for (the new one on a move)
        AdminUser.spend_traffic(user, wiped, new_owner.id if new_owner else old_owner_id, regive=True)
        user_driver.remove_client(user)
        dbuser = User.add_or_update(old_uuid=uuid, **payload) or abort(502, "Unknown issue! User is not patched")
        if dbuser.is_active:
            user_driver.add_client(dbuser)
        hutils.apply_users.quick_apply_users(users_only=True)
        hutils.node.parent.notify_childs_users_changed()
        return dbuser.to_schema()

    @app.output(SuccessfulSchema)
    def delete(self, uuid):
        """User: Delete a User"""
        user = self._scoped_user(uuid)
        user.remove()
        hutils.apply_users.quick_apply_users(users_only=True)
        hutils.node.parent.notify_childs_users_changed()
        return {"status": 200, "msg": "ok"}
