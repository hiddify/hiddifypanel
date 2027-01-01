from flask.views import MethodView
from loguru import logger

from hiddifypanel import g, hutils
from hiddifypanel.auth import login_required
from hiddifypanel.cache import cache
from hiddifypanel.database import db
from hiddifypanel.models import ChildMode, ConfigEnum, set_hconfig


class UnregisterParentApi(MethodView):
    """The parent removed this node: forget the parent and become a standalone panel again."""

    decorators = [login_required(node_auth=True)]

    def post(self):
        parent = g.node
        if hutils.node.child.is_earlier_parent(parent):
            logger.warning(f"Earlier parent {parent.unique_id} removed this node: forgotten, the current parent stays")
        else:
            logger.info(f"Parent {parent.unique_id} removed this node: switching to standalone")
            set_hconfig(ConfigEnum.parent_panel, "", commit=False)
            hutils.node.child.drop_usage_for_parent()
        # The parent's row on this node (mode=parent) is what authenticates it; drop it too.
        if parent is not None and parent.id != 0 and parent.mode == ChildMode.parent:
            hutils.node.parent.delete_child_rows(parent)
        db.session.commit()
        cache.invalidate_all_cached_functions()
        return {"status": 200, "msg": "ok"}
