from apiflask import abort
from flask.views import MethodView

from hiddifypanel import current_app as app
from hiddifypanel import admin_capabilities as caps
from hiddifypanel import g, hutils
from hiddifypanel.auth import login_required
from hiddifypanel.drivers import user_driver
from hiddifypanel.models import AdminUser, User
from hiddifypanel.models.user import ONE_GIG
from hiddifypanel.models.role import Role

from . import resolve_added_by_uuid
from .users_page_api import require_given_traffic
from .schema import PostUserSchema, UserSchema


class UsersApi(MethodView):
    decorators = [login_required({Role.super_admin, Role.admin, Role.agent})]

    @app.output(list[UserSchema])
    def get(self):
        """User: List users of current admin"""

        users = User.query.filter(
            User.added_by.in_(g.account.recursive_sub_admins_ids()),
            User.deleted.is_(False),
        ).all() or abort(404, "You have no user")
        return [user.to_schema() for user in users]

    @app.input(PostUserSchema, arg_name="data")
    @app.output(UserSchema)
    def post(self, data: PostUserSchema):
        """User: Create a user"""
        payload = data.model_dump(exclude_none=True)
        if payload.get("preferred_outbound_slug"):
            caps.require(caps.OVERRIDE_PREFERRED_OUTBOUND)

        if payload.get("uuid"):
            existing = User.query.filter(User.uuid == payload["uuid"]).first()
            if existing and not existing.deleted:
                abort(400, "The user exists")
            if existing and existing.deleted:
                existing.purge(commit=False)

        payload["added_by_uuid"] = resolve_added_by_uuid(payload.get("added_by_uuid"))
        # Its data is given out by its owner and the admins above (max_total_usage_GB)
        owner = AdminUser.by_uuid(payload["added_by_uuid"]) if payload.get("added_by_uuid") else g.account
        if problem := AdminUser.placing_problem(owner):
            abort(400, problem)
        if not owner.can_have_more_users():
            abort(400, "User limit reached: you have no users, active users or traffic left")
        # (no usage_limit_GB sent: the user gets the column default, which is given out too)
        limit_GB = payload.get("usage_limit_GB")
        new_limit = int(limit_GB * ONE_GIG) if limit_GB is not None else User.__table__.c.usage_limit.default.arg
        require_given_traffic(None, owner.id, 0, new_limit, 0)

        dbuser = User.add_or_update(**payload) or abort(502, "Unknown issue: User is not added")
        user_driver.add_client(dbuser)
        hutils.apply_users.quick_apply_users(users_only=True)
        hutils.node.parent.notify_childs_users_changed()
        return dbuser.to_schema()
