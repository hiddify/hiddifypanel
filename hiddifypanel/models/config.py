from typing import TYPE_CHECKING, Any

from loguru import logger
from sqlalchemy import Boolean, Enum, ForeignKey, Text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column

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


def current_child_id() -> int:
    """The child whose settings are meant when none is given: the request's (g.child), else this panel's own (0). No
    query: the root child row does not exist yet on a fresh database (Child.current() is None there)."""
    from flask import has_app_context

    from hiddifypanel import g

    if has_app_context() and getattr(g, "child", None) is not None:
        return g.child.id
    return 0


def _with_child(cached):
    """A public function over ``cached``, whose last argument is the child id: the child is always resolved before the
    cache is used. Otherwise ``f(key)`` called for a node (g.child) and for this panel share one cache key, and each one
    reads the other's value (a switch saved as off showed on again)."""

    def resolve(args, kwargs):
        args, kwargs = list(args), dict(kwargs)
        n = cached.__wrapped__.__code__.co_argcount - 1  # the child id's position
        if len(args) > n:
            args[n] = current_child_id() if args[n] is None else args[n]
        else:  # by name: a positional one would bind to the key when the key is passed by name too
            kwargs["child_id"] = current_child_id() if kwargs.get("child_id") is None else kwargs["child_id"]
        return args, kwargs

    def wrapper(*args, **kwargs):
        args, kwargs = resolve(args, kwargs)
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


hconfig = _with_child(_hconfig)


def set_hconfig(key: ConfigEnum, value: str | int | bool, child_id: int | None = None, commit: bool = True):
    if child_id is None:
        child_id = current_child_id()

    if key.type is int and value is not None:
        int(value)  # for testing int

    hconfig.invalidate(key, child_id)
    get_hconfigs.invalidate_all()
    # The installer reads this one (all-configs): without it a feature enabled just before Install/Apply is still off for up to 500 s.
    get_hconfigs_json.invalidate_all()
    old_v = None
    if key.type == bool:
        dbconf = db.session.query(BoolConfig).filter(BoolConfig.key == key, BoolConfig.child_id == child_id).first()
        if not dbconf:
            dbconf = BoolConfig(key=key, value=value, child_id=child_id)
            db.session.add(dbconf)
        else:
            old_v = dbconf.value
    else:
        value = str(value)
        dbconf = db.session.query(StrConfig).filter(StrConfig.key == key, StrConfig.child_id == child_id).first()
        if not dbconf:
            dbconf = StrConfig(key=key, value=value, child_id=child_id)
            db.session.add(dbconf)
        else:
            old_v = dbconf.value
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
            model = BoolConfig if key.type == bool else StrConfig
            existing = db.session.query(model).filter(model.key == key, model.child_id == child_id).first()
            if existing:
                existing.value = value
                db.session.commit()
            else:
                raise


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
