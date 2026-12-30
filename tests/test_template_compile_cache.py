"""A template text is compiled once, and what is random or belongs to one user is still worked out at every render."""

from __future__ import annotations

from unittest import mock

import pytest
from jinja2 import Environment

from hiddifypanel.proxy_v3.config_builder import jinja_render
from hiddifypanel.proxy_v3.context_vars import domain as domain_vars


@pytest.fixture(autouse=True)
def fresh():
    jinja_render.clear_jinja_template_caches()
    jinja_render._compiled.clear()
    with mock.patch.object(jinja_render, "_template_map", return_value={"part": "[{{ name }}]"}):
        yield
    jinja_render.clear_jinja_template_caches()
    jinja_render._compiled.clear()


def render(text, **context):
    return jinja_render.render_template_text(text, 0, context)


def test_a_text_is_compiled_until_it_comes_again_and_rendered_for_each_user():
    with mock.patch.object(Environment, "_generate", autospec=True, side_effect=Environment._generate) as compiled:
        text = "{% include 'part' %}-{{ name|upper }}"
        assert [render(text, name=n) for n in ("ali", "sara", "ali", "sara")] == ["[ali]-ALI", "[sara]-SARA", "[ali]-ALI", "[sara]-SARA"]
        assert compiled.call_count == 3  # the text twice, the included part once (the environment keeps it)
        for _ in range(3):
            jinja_render.clear_jinja_template_caches()  # a new environment (every minute, or a changed template)
            assert render(text, name="reza") == "[reza]-REZA"
        assert compiled.call_count == 4  # the included part its second time, then nothing


def test_the_texts_of_single_users_are_not_kept():
    """The finished proxies of a user are compiled with the client's shell: a new text for each user."""
    for i in range(50):
        render(f"{{% block outbounds %}}{{# user {i} #}}{'x' * 1000}{{% endblock %}}")
    big = "y" * (jinja_render._CompiledTexts.TEXT_MAX + 1)
    assert [render(big) for _ in range(3)] == [big] * 3
    assert not jinja_render._compiled.codes and jinja_render._compiled.size == 0


def test_a_users_text_that_comes_again_never_pushes_out_the_templates():
    """An app refreshing the same subscription: its text is kept too, within the limit, and goes before the templates."""
    with mock.patch.object(jinja_render._CompiledTexts, "TOTAL_MAX", 50_000):
        templates = [f"{{{{ name }}}} template {i}" for i in range(20)]
        for i in range(100):
            for text in templates:
                render(text, name="n")
            own = f"user {i} " + "z" * 5000
            assert render(own) + render(own) == own * 2
            assert jinja_render._compiled.size <= 50_000
        assert all((text, None, None) in jinja_render._compiled.codes for text in templates)
        assert jinja_render._compiled.size == sum(len(k[0]) for k in jinja_render._compiled.codes)


def test_a_changed_template_is_used():
    assert render("{% include 'part' %}", name="a") == "[a]"
    jinja_render.clear_jinja_template_caches()
    with mock.patch.object(jinja_render, "_template_map", return_value={"part": "<{{ name }}>"}):
        assert render("{% include 'part' %}", name="a") == "<a>"


def test_a_random_choice_of_constants_is_made_at_every_render():
    got = {render('{{ ["Android", "macOS", "Windows"]|choose_random }}') for _ in range(80)}
    assert got == {"Android", "macOS", "Windows"}
    assert {render("{{ 'a,b'|choose_random }}") for _ in range(60)} == {"a", "b"}


def test_the_ip_label_of_a_host_is_not_asked_for_again_at_once():
    domain_vars._labels.clear()
    with mock.patch.object(domain_vars, "_ip_version_label", side_effect=["IP4", "IP6"]) as ask, mock.patch.object(domain_vars.time, "monotonic", side_effect=[100.0, 101.0, 100.0 + domain_vars._LABEL_TTL + 1]):
        assert [domain_vars.ip_version_label("a.example") for _ in range(3)] == ["IP4", "IP4", "IP6"]
        assert ask.call_count == 2
    domain_vars._labels.clear()


def test_whether_a_proxy_is_on_is_asked_once_for_the_domain_editor():
    from types import SimpleNamespace

    from hiddifypanel.panel.commercial.restapi.v2.admin import domains_page_api as page

    asked = []

    class Proxy(SimpleNamespace):
        @property
        def enable(self):
            asked.append(self.id)
            return self.id != 2

    got = []
    with mock.patch.object(page, "CustomProxy") as model, mock.patch.object(page, "list_domain_proxy_options", side_effect=lambda **kw: got.append([p.id for p in kw["enabled_proxies"]]) or []):
        model.query.filter.return_value.all.return_value = [Proxy(id=1), Proxy(id=2), Proxy(id=3)]
        page._compatible_proxies(0)
    assert asked == [1, 2, 3] and len(got) > 20 and all(ids == [1, 3] for ids in got)
