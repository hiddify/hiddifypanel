# from flask_simplelogin import login_required

from apiflask import abort
from flask import jsonify, request
from flask_restful import Resource

from hiddifypanel import hutils
from hiddifypanel.auth import login_required
from hiddifypanel.drivers import user_driver
from hiddifypanel.models import *
from hiddifypanel.panel import hiddify


class UserResource(Resource):
    decorators = [login_required({Role.super_admin})]

    def get(self):
        uuid = request.args.get("uuid")
        if uuid:
            user = User.by_uuid(uuid) or abort(404, "user not found")
            return jsonify(user.to_dict())

        users = User.query.all() or abort(502, "WTF!")
        return jsonify([user.to_dict() for user in users])

    def post(self):
        data = request.json
        uuid = data.get("uuid") or abort(422, "Parameter issue: 'uuid'")
        User.add_or_update(**data)
        user = User.by_uuid(uuid) or abort(502, "unknown issue! user is not added")
        user_driver.add_client(user)
        hutils.apply_users.quick_apply_users(users_only=True)
        hutils.node.parent.notify_childs_users_changed()
        return jsonify({"status": 200, "msg": "ok"})

    def delete(self):
        uuid = request.args.get("uuid") or abort(422, "Parameter issue: 'uuid'")
        user = User.by_uuid(uuid) or abort(404, "user not found")
        user.remove()
        hutils.apply_users.quick_apply_users(users_only=True)
        hutils.node.parent.notify_childs_users_changed()
        return jsonify({"status": 200, "msg": "ok"})


class AdminUserResource(Resource):
    decorators = [login_required({Role.super_admin})]

    def get(self, uuid=None):
        uuid = request.args.get("uuid")
        if uuid:
            admin = AdminUser.by_uuid(uuid) or abort(404, "user not found")
            return jsonify(admin.to_dict())

        admins = AdminUser.query.all() or abort(502, "WTF!")
        return jsonify([admin.to_dict() for admin in admins])

    def post(self):
        data = request.json
        uuid = data.get("uuid") or abort(422, "Parameter issue: 'uuid'")
        from hiddifypanel import g
        from hiddifypanel.database import db
        from hiddifypanel.models.quota_notice import quota_snapshot, record_quota_changes

        existing = AdminUser.by_uuid(uuid, create=False)
        before = quota_snapshot(existing) if existing else None
        parent_before = existing.parent_admin_id if existing else None
        counter_before = (existing.current_usage or 0) if existing else 0
        admin = AdminUser.add_or_update(commit=False, **data)
        from hiddifypanel.models.admin import acting_super

        # the super admin's raise is its gift; moved by it under another parent: all of its quotas
        by_super = acting_super()
        admin.note_quota_change(before, by_super=by_super, whole=by_super and existing is not None and admin.parent_admin_id != parent_before)
        # Its traffic counter set to 0: the same usage reset as the Admins page and the v2 API
        # (only a counter that was not 0: a client sending back what it read must not reset it)
        if existing is not None and counter_before and "current_usage_GB" in data and data["current_usage_GB"] == 0 and admin.mode != AdminMode.super_admin:
            try:
                admin.reset_by_admin(by_super=by_super)
            except ValueError as e:
                abort(400, str(e))
        db.session.flush()
        record_quota_changes(admin, before, getattr(g, "account", None))  # the agent sees it in the bell
        db.session.commit()
        hutils.node.parent.notify_childs_users_changed()
        return jsonify({"status": 200, "msg": "ok"})

    def delete(self):
        uuid = request.args.get("uuid") or abort(422, "Parameter issue: 'uuid'")
        admin = AdminUser.by_uuid(uuid) or abort(404, "admin not found")
        admin.remove()
        hutils.node.parent.notify_childs_users_changed()
        return jsonify({"status": 200, "msg": "ok"})


# class DomainResource(Resource):
#     def get(self,domain=None):
#         if domain:
#             product = Domain.query.filter(Domain.domain==domain).first() or abort(204)
#             return jsonify(hiddify.domain_dict(product))
#         products = Domain.query.all() or abort(204)
#         return jsonify(
#             [hiddify.domain_dict(product) for product in products]
#         )
#     def post(self):
#         hiddify.add_or_update_domain(**request.json)
#         return jsonify({'status':200,'msg':'ok'})

# class ParentDomainResource(Resource):
#     def get(self,parent_domain=None):
#         if domain:
#             product = ParentDomain.query.filter(ParentDomain.domain==domain).first() or abort(204)
#             return jsonify(hiddify.parent_domain_dict(product))
#         products = ParentDomain.query.all() or abort(204)
#         return jsonify(
#             [hiddify.parent_domain_dict(product) for product in products]
#         )
#     def post(self):
#         hiddify.add_or_update_parent_domain(**request.json)
#         return jsonify({'status':200,'msg':'ok'})

# class ConfigResource(Resource):
#     def get(self,key=None,child_id=0):
#         if key:
#             return jsonify(hconfig(key,child_id))
#         return jsonify(get_hconfigs(child_id))

#     def post(self):
#         hiddify.add_or_update_config(**request.json)
#         return jsonify({'status':200,'msg':'ok'})


class HelloResource(Resource):
    def get(self):
        return jsonify({"status": 200, "msg": "ok"})


# class UpdateUsageResource(Resource):
#     def get(self):
#         return jsonify({"status": 200, "msg": "ok"})
