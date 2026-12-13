from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import datetime
from enum import auto
from typing import TYPE_CHECKING, Any

from flask import has_app_context
from loguru import logger
from sqlalchemy import DateTime, Enum, String, inspect, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.orm.attributes import set_committed_value
from strenum import StrEnum

from hiddifypanel import g
from hiddifypanel.database import db

if TYPE_CHECKING:
    from hiddifypanel.models.config import BoolConfig, StrConfig
    from hiddifypanel.models.domain import Domain
    from hiddifypanel.models.external_model.node import ChildModel
    from hiddifypanel.models.proxy import Proxy
    from hiddifypanel.models.usage import DailyUsage


class ChildMode(StrEnum):
    virtual = auto()
    remote = auto()  # it's child
    parent = auto()


# the child model is node


class Child(db.Model):  # type: ignore
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200))
    mode: Mapped[ChildMode] = mapped_column(Enum(ChildMode), default=ChildMode.virtual)
    node_base_url: Mapped[str] = mapped_column(String(200), default="")
    # ip = db.Column(db.String(200), nullable=False, unique=True)
    unique_id: Mapped[str] = mapped_column(String(200), default=lambda: str(uuid.uuid4()), unique=True)
    last_node_to_parent_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.min)
    last_parent_to_node_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.min)
    domains: Mapped[list[Domain]] = relationship("Domain", cascade="all,delete", backref="child")
    proxies: Mapped[list[Proxy]] = relationship("Proxy", cascade="all,delete", backref="child")
    boolconfigs: Mapped[list[BoolConfig]] = relationship("BoolConfig", cascade="all,delete", backref="child")
    strconfigs: Mapped[list[StrConfig]] = relationship("StrConfig", cascade="all,delete", backref="child")
    dailyusages: Mapped[list[DailyUsage]] = relationship("DailyUsage", cascade="all,delete", backref="child")

    def to_model(self) -> ChildModel:
        from hiddifypanel.models.external_model.node import ChildModel

        return ChildModel(
            id=self.id,
            name=self.name,
            mode=self.mode,
            unique_id=self.unique_id,
            node_base_url=self.node_base_url or "",
            last_node_to_parent_time=self.last_node_to_parent_time,
            last_parent_to_node_time=self.last_parent_to_node_time,
        )

    def to_dict(self):
        return self.to_model().to_dict()

    def mark_node_to_parent(self, when: datetime | None = None, *, commit: bool = False) -> None:
        self._touch("last_node_to_parent_time", when or datetime.now(), commit=commit)

    def mark_parent_to_node(self, when: datetime | None = None, *, commit: bool = False) -> None:
        self._touch("last_parent_to_node_time", when or datetime.now(), commit=commit)

    def _touch(self, column: str, when: datetime, *, commit: bool) -> None:
        """Record a node heartbeat.

        Concurrent requests from one node update this row, and MariaDB 11.6+
        (innodb_snapshot_isolation) rejects updating a row changed after the session's
        snapshot (error 1020). So a saved, otherwise unchanged row gets an atomic UPDATE
        in its own short transaction; the heartbeat is best-effort and never fails the request.
        """
        if commit:
            db.session.commit()  # callers rely on this to persist their own pending work
        state = inspect(self)
        if not state.persistent or state.modified:
            # New row, or other pending changes to it: saved together with them.
            setattr(self, column, when)
            if commit:
                db.session.commit()
            return
        try:
            with db.engine.begin() as conn:
                conn.execute(update(Child).where(Child.id == self.id).values({column: when}))
        except OperationalError as exc:
            logger.warning(f"Could not update {column} of child {self.id}: {exc}")
            return
        set_committed_value(self, column, when)

    @staticmethod
    def add_or_update(commit=True, **data) -> Child:
        from hiddifypanel.models.external_model.node import ChildModel

        return Child.upsert(ChildModel.coerce(data), commit=commit)

    @staticmethod
    def upsert(data: ChildModel, *, commit: bool = True) -> Child:
        # By the stable unique_id first: ids differ between panels, and another node may have this row's id here (its
        # row was overwritten with this one's unique_id). The id only for a row without a unique_id.
        dbchild = Child.query.filter(Child.unique_id == data.unique_id).first() if data.unique_id else None
        if not dbchild and not data.unique_id and data.id is not None:
            dbchild = Child.query.filter(Child.id == data.id).first()
        if not dbchild:
            dbchild = Child()
            db.session.add(dbchild)
        dbchild.name = data.name
        dbchild.mode = data.mode
        dbchild.unique_id = data.unique_id
        if data.node_base_url is not None:  # older backups carry none: keep what the row has
            dbchild.node_base_url = data.node_base_url
        if data.last_node_to_parent_time is not None:
            dbchild.last_node_to_parent_time = data.last_node_to_parent_time
        if data.last_parent_to_node_time is not None:
            dbchild.last_parent_to_node_time = data.last_parent_to_node_time
        if commit:
            db.session.commit()
        return dbchild

    @staticmethod
    def bulk_register(childs: Iterable[Any], commit=True):
        from hiddifypanel.models.external_model.node import ChildModel

        for row in ChildModel.coerce_many(childs):
            Child.upsert(row, commit=False)
        if commit:
            db.session.commit()

    @classmethod
    def by_id(cls, id: int) -> Child:
        return db.session.query(Child).filter(Child.id == id).first()

    @classmethod
    def by_unique_id(cls, unique_id: str) -> Child:
        return db.session.query(Child).filter(Child.unique_id == unique_id).first()

    @classmethod
    def current(cls) -> Child:
        if has_app_context() and hasattr(g, "child"):
            return g.child
        child = Child.by_id(0)
        # if child is None:
        #     tmp_uuid = str(uuid.uuid4())
        #     db.session.add(Child(id=0, unique_id=tmp_uuid, name="Root"))
        #     db.session.commit()
        #     db_execute(f"update child set id=0 where unique_id='{tmp_uuid}'", commit=True)
        #     child = Child.by_id(0)
        return child

    @staticmethod
    def node() -> Child | None:
        """Authenticated peer node from ``g.node`` (parent/child API key auth)."""
        if has_app_context() and hasattr(g, "node"):
            return getattr(g, "node", None)
        return None
