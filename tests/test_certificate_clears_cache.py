"""The cached domains hold their certificate: a new one has to clear them, or the cores are rebuilt with the old one."""

import pytest
from flask import Flask

from hiddifypanel.cache import CacheMode
from hiddifypanel.database import db
from hiddifypanel.models import Domain, DomainType
from hiddifypanel.models.cache_events import changed_cache_modes
from hiddifypanel.models.tls_store import TlsStore


@pytest.fixture
def row():
    app = Flask("cert-cache-test")
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite://"
    db.init_app(app)
    with app.app_context():
        db.create_all()
        domain = Domain(domain="a.example", mode=DomainType.direct, child_id=0)
        db.session.add(domain)
        db.session.flush()
        row = TlsStore(domain_id=domain.id, certificate="self-signed", private_key="k")
        db.session.add(row)
        db.session.flush()
        yield row
        db.session.rollback()
        db.drop_all()


def test_a_new_certificate_clears_the_domains(row):
    row.certificate = "issued"
    assert CacheMode.domains in changed_cache_modes(db.session)


def test_a_failed_renewal_does_not(row):
    row.last_renewal_error = "rate limited"
    assert CacheMode.domains not in changed_cache_modes(db.session)
