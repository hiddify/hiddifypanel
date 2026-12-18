from typing import TYPE_CHECKING, Any

from loguru import logger
from sqlalchemy import Boolean, Enum, ForeignKey, Text, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column

from hiddifypanel import Events
from hiddifypanel.cache import CacheMode, cache
from hiddifypanel.database import db
from hiddifypanel.models.child import Child, ChildMode
from hiddifypanel.models.config_enum import ConfigEnum

if TYPE_CHECKING:
    from hiddifypanel.models.external_model.node import HConfigModel


class BoolConfig(db.Model):
    child_id: Mapped[int] = mapped_column(ForeignKey("child.id"), primary_key=True, default=0)
    # category = db.Column(db.String(128), primary_key=True)
    key: Mapped[ConfigEnum] = mapped_column(Enum(ConfigEnum), primary_key=True)
    value: Mapped[bool | None] = mapped_column(Boolean)

    def to_model(self) -> "HConfigModel":
        from hiddifypanel.models.external_model.node import HConfigModel

        return HConfigModel(key=self.key, value=self.value, child_unique_id=self.child.unique_id if self.child else "")

    def to_dict(self):
        return self.to_model().to_dict()

    @staticmethod
    def from_schema(schema):
        return schema.dump(BoolConfig())

    def to_schema(self):
        conf_dict = self.to_dict()
        from hiddifypanel.panel.commercial.restapi.v2.parent.schema import HConfigSchema

        return HConfigSchema.model_validate(conf_dict)


class StrConfig(db.Model):
    child_id: Mapped[int] = mapped_column(ForeignKey("child.id"), primary_key=True, default=0)
    # category = db.Column(db.String(128), primary_key=True)
    key: Mapped[ConfigEnum] = mapped_column(Enum(ConfigEnum), primary_key=True, default=ConfigEnum.admin_secret)
    value: Mapped[str | None] = mapped_column(Text)

    def to_model(self) -> "HConfigModel":
        from hiddifypanel.models.external_model.node import HConfigModel

        return HConfigModel(key=self.key, value=self.value, child_unique_id=self.child.unique_id if self.child else "")

    def to_dict(self: "StrConfig"):
        return self.to_model().to_dict()

    @staticmethod
    def from_schema(schema):
        return schema.dump(StrConfig())

    def to_schema(self):
        conf_dict = self.to_dict()
        from hiddifypanel.panel.commercial.restapi.v2.parent.schema import HConfigSchema

        return HConfigSchema.model_validate(conf_dict)


#: Settings the panel itself writes all the time (usage checks, node sync): no config is built from them, so a commit
#: does not clear the caches for them (models/cache_events.py), and hconfig() does not cache them.
BOOKKEEPING_SETTINGS = frozenset({"last_priodic_usage_check", "last_users_sync", "parent_sync_cursor"})


def current_child_id() -> int:
    """The child whose settings are meant when none is given: the request's (g.child), else this panel's own (0). No
    query: the root child row does not exist yet on a fresh database (Child.current() is None there)."""
    from flask import has_app_context

    from hiddifypanel import g

    if has_app_context() and getattr(g, "child", None) is not None:
        return g.child.id
    return 0


def _with_child(cached, uncached_keys: frozenset[str] = frozenset()):
    """A public function over ``cached``, whose last argument is the child id: the child is always resolved before the
    cache is used. Otherwise ``f(key)`` called for a node (g.child) and for this panel share one cache key, and each one
    reads the other's value (a switch saved as off showed on again)."""

    code = cached.__wrapped__.__code__
    names = code.co_varnames[: code.co_argcount]  # the child id is the last one

    def resolve(args, kwargs):
        # Always positional: the cache key follows the order the arguments are given in, so f(child_id=2, key=k) and
        # f(k, 2) would be two keys, and invalidate(k, 2) would leave the first one.
        if kwargs or len(args) < len(names):
            kwargs = dict(kwargs)
            args = (*args, *(kwargs.pop(name, None) for name in names[len(args) :]))
            if kwargs:
                raise TypeError(f"{code.co_name}() got unexpected arguments {sorted(kwargs)}")
            if any(a is None for a in args[:-1]):
                raise TypeError(f"{code.co_name}() missing arguments {list(names[:-1])}")
        if args[-1] is None:
            args = (*args[:-1], current_child_id())
        return args, {}

    def wrapper(*args, **kwargs):
        args, kwargs = resolve(args, kwargs)
        if uncached_keys and str(getattr(args[0], "value", args[0])) in uncached_keys:
            return cached.__wrapped__(*args)  # already resolved
        return cached(*args, **kwargs)

    def invalidate(*args, **kwargs):
        args, kwargs = resolve(args, kwargs)
        cached.invalidate(*args, **kwargs)

    def uncached(*args, **kwargs):
        args, kwargs = resolve(args, kwargs)
        return cached.__wrapped__(*args, **kwargs)

    wrapper.__name__, wrapper.__qualname__, wrapper.__doc__ = cached.__name__.lstrip("_"), cached.__qualname__.lstrip("_"), cached.__doc__
    wrapper.invalidate, wrapper.invalidate_all, wrapper.__wrapped__, wrapper.cached = invalidate, cached.invalidate_all, uncached, cached
    return wrapper


@cache.cache(ttl=500, modes=(CacheMode.settings, CacheMode.nodes))
def _hconfig(key: ConfigEnum, child_id: int):  # -> str | int | StrEnum | None:
    value = None
    try:
        if key.type == bool:
            bool_conf = db.session.query(BoolConfig).filter(BoolConfig.key == key, BoolConfig.child_id == child_id).first()
            if bool_conf:
                value = bool_conf.value
            else:
                logger.warning(f"bool {key} not found ")
        else:
            str_conf = db.session.query(StrConfig).filter(StrConfig.key == key, StrConfig.child_id == child_id).first()
            if str_conf:
                value = str_conf.value
            else:
                logger.warning(f"str {key} not found ")
    except BaseException:
        logger.exception(f"{key} error!")
        raise
    if value is not None:
        if key.type == int:
            return int(value)
        elif hasattr(key.type, "from_str"):
            return key.type.from_str(value)

    return value


# The bookkeeping settings (node sync cursor, last usage check, ...) are written all the time and read by the jobs
# that write them; a commit does not clear them from the cache (models/cache_events.py), so a read racing a write
# would keep the old value for 500 s. They are read from the database instead.
hconfig = _with_child(_hconfig, uncached_keys=BOOKKEEPING_SETTINGS)


def set_hconfig(key: ConfigEnum, value: str | int | bool, child_id: int | None = None, commit: bool = True):
    if child_id is None:
        child_id = current_child_id()

    if key.type is int and value is not None:
        int(value)  # for testing int

    _forget_cached(key, child_id)
    # A read before the transaction ends can cache a value that is then rolled back (or, from another request, the old
    # one): the written keys are cleared again when the transaction ends (_forget_written_settings).
    db.session.info.setdefault(_WRITTEN, set()).add((key, child_id))
    model = BoolConfig if key.type == bool else StrConfig
    if model is StrConfig:
        value = str(value)
    old_v = None
    dbconf = db.session.query(model).filter(model.key == key, model.child_id == child_id).first()
    if dbconf:
        old_v = dbconf.value
    else:
        dbconf = model(key=key, value=value, child_id=child_id)
        db.session.add(dbconf)
    dbconf.value = value
    logger.trace(f"changing {key} from {old_v} to {value}")
    Events.config_changed.notify(conf=dbconf, old_value=old_v)

    if child_id == 0 and key.hide_in_virtual_child:
        for child in Child.query.filter(Child.mode == ChildMode.virtual, Child.id != 0).all():
            set_hconfig(key, value, child.id)

    if commit:
        try:
            db.session.commit()
        except IntegrityError:
            # another process inserted the same row between our existence check and insert
            db.session.rollback()
            existing = db.session.query(model).filter(model.key == key, model.child_id == child_id).first()
            if existing:
                existing.value = value
                db.session.info.setdefault(_WRITTEN, set()).add((key, child_id))  # cleared again after this commit
                db.session.commit()
            else:
                raise


_WRITTEN = "hconfig_written"


def _forget_cached(key: ConfigEnum, child_id: int) -> None:
    hconfig.invalidate(key, child_id)
    get_hconfigs.invalidate(child_id)
    # The installer reads this one (all-configs): without it a feature enabled just before Install/Apply is still off for up to 500 s.
    get_hconfigs_json.invalidate(child_id)


@event.listens_for(Session, "after_transaction_end")
def _forget_written_settings(session: Session, transaction) -> None:
    # The outermost transaction ended: committed, rolled back, or closed at the end of a failed request (close()/remove()
    # fire no rollback event). Either way the written keys are cleared once more, so nothing read before the end stays:
    # an uncommitted value, a value undone by a SAVEPOINT rollback, or the old value read by another request before the
    # commit. Only these keys, no SCAN: caches built from them meanwhile (get_all_hconfigs, ...) still wait for their TTL.
    if transaction.parent is not None or not (written := session.info.pop(_WRITTEN, None)):
        return
    # each clear on its own: a Redis error on one must not leave the others
    clears = [(hconfig.invalidate, (key, child_id)) for key, child_id in written if key.value not in BOOKKEEPING_SETTINGS]
    for child_id in {child_id for _key, child_id in written}:  # the dicts once per child
        clears += [(get_hconfigs.invalidate, (child_id,)), (get_hconfigs_json.invalidate, (child_id,))]
    for clear, args in clears:
        try:
            clear(*args)
        except Exception:
            logger.exception(f"clearing the settings cache {args} failed")


def __parse_hconfig(u: StrConfig) -> Any:
    if u.value is None:
        return None
    if u.key.type == bool:
        return bool(u.value)

    if u.key.type == int:
        return int(u.value)

    return u.value


@cache.cache(ttl=500, modes=(CacheMode.settings, CacheMode.nodes))
def _get_hconfigs(child_id: int) -> dict[ConfigEnum, bool | int | str]:
    return {
        u.key: __parse_hconfig(u)
        for u in [
            *BoolConfig.query.filter(BoolConfig.child_id == child_id).all(),
            *StrConfig.query.filter(StrConfig.child_id == child_id).all(),
        ]
    }


get_hconfigs = _with_child(_get_hconfigs)


@cache.cache(ttl=500, modes=(CacheMode.settings, CacheMode.nodes))
def _get_hconfigs_json(child_id: int) -> dict[str, bool | int | str]:
    return {str(k): v for k, v in get_hconfigs(child_id).items()}


get_hconfigs_json = _with_child(_get_hconfigs_json)


def get_hconfigs_childs_json(child_ids: list[int]):
    if len(child_ids) == 0:
        child_ids = [c.id for c in Child.query.all()]
    return {c: get_hconfigs_json(c) for c in child_ids}


def add_or_update_config(commit: bool = True, child_id: int | None = None, override_unique_id: bool = True, **config):
    from hiddifypanel.models.external_model.node import HConfigModel

    upsert_config(HConfigModel.coerce(config), commit=commit, child_id=child_id, override_unique_id=override_unique_id)


def upsert_config(data: "HConfigModel", *, commit: bool = True, child_id: int | None = None, override_unique_id: bool = True) -> None:
    if child_id is None:
        child_id = current_child_id()
    ckey = data.key
    if ckey is None:  # unknown key (e.g. from a newer/older panel)
        return
    if ckey == ConfigEnum.unique_id and not override_unique_id:
        return
    if ckey in [ConfigEnum.db_version]:
        return
    value = data.typed_value()
    if value is None:  # formerly stored as the string "None"
        return
    set_hconfig(ckey, str(value) if isinstance(value, float) else value, child_id, commit=commit)


#: Backups older than this do not restore ``vless_flow`` / ``vless_encryption`` / ``vless_decryption``.
_VLESS_SETTINGS_DB_VERSION = 150


def bulk_register_configs(hconfigs, commit: bool = True, froce_child_unique_id: str | None = None, override_unique_id: bool = True):
    from hiddifypanel.models.external_model.node import HConfigModel
    from hiddifypanel.panel import hiddify

    rows = list(HConfigModel.coerce_many(hconfigs))
    # Backups from before db_version 150 hold flow / encryption values that no longer apply: keep the current ones.
    # Decryption is included: an old backup has no matching key, and restoring one would leave Xray activating.
    old_backup = set()
    for row in rows:
        if row.key == ConfigEnum.db_version:
            try:
                if int(row.typed_value()) < _VLESS_SETTINGS_DB_VERSION:
                    old_backup.add(row.child_unique_id)
            except (TypeError, ValueError):
                pass
    for row in rows:
        if row.key == ConfigEnum.unique_id and not override_unique_id:
            continue
        if row.key in (ConfigEnum.vless_flow, ConfigEnum.vless_encryption, ConfigEnum.vless_decryption) and row.child_unique_id in old_backup:
            continue
        child_id = hiddify.child_id_from_row({"child_unique_id": row.child_unique_id}, froce_child_unique_id)
        upsert_config(row, commit=False, child_id=child_id, override_unique_id=override_unique_id)
    if commit:
        db.session.commit()
