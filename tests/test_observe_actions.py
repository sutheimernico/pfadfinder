import pytest

from pfadfinder.actions import InvalidAction, action_schema, execute, parse_action
from pfadfinder.change import describe_change
from pfadfinder.observe import observe, render
from pfadfinder.types import Action, Element, Observation


def _obs(*ids):
    return Observation(
        url="u",
        title="t",
        text="",
        elements=tuple(Element(i, "button", f"b{i}", "button") for i in ids),
    )


@pytest.mark.browser
def test_observe_lists_visible_elements_with_stable_ids(page, form_url):
    page.goto(form_url)
    first = observe(page)
    second = observe(page)
    assert first.ids() == second.ids()
    names = [e.name for e in first.elements]
    assert names == ["Username", "Password", "Bob", "Size", "Submit", "Next page"]
    assert len(set(first.ids())) == len(first.ids())
    by_name = {e.name: e for e in first.elements}
    assert by_name["Size"].role == "combobox"
    assert by_name["Size"].options == ("S", "M", "L")
    assert by_name["Bob"].role == "checkbox"
    assert by_name["Password"].role == "textbox"


@pytest.mark.browser
def test_observe_excludes_hidden_and_miniwob_chrome(page, form_url):
    page.goto(form_url)
    obs = observe(page)
    names = " ".join(e.name for e in obs.elements)
    assert "Hidden" not in names and "Cover" not in names
    assert "Secret goal" not in obs.text and "Time left" not in obs.text
    assert "Invisible text" not in obs.text
    assert "Welcome message" in obs.text


@pytest.mark.browser
def test_ids_survive_dom_changes_and_text_budget(page, form_url):
    page.goto(form_url)
    before = {e.name: e.id for e in observe(page).elements}
    page.evaluate("document.body.insertAdjacentHTML('afterbegin', '<button>New</button>')")
    after = {e.name: e.id for e in observe(page, text_chars=10).elements}
    assert after["Submit"] == before["Submit"]
    assert after["New"] not in before.values()
    assert len(observe(page, text_chars=10).text) <= 10


@pytest.mark.browser
def test_render_format(page, form_url):
    page.goto(form_url)
    out = render(observe(page))
    assert '"Username" value=""' in out
    assert 'combobox "Size" value="S" options=[S|M|L]' in out
    assert 'button "Submit"' in out
    assert "TEXT:" in out and "Welcome message" in out


@pytest.mark.browser
def test_execute_click_type_select_and_change(page, form_url):
    page.goto(form_url)
    obs = observe(page)
    ids = {e.name: e.id for e in obs.elements}
    assert execute(page, Action("type", ids["Username"], "ann")).ok
    assert execute(page, Action("select", ids["Size"], "L")).ok
    assert execute(page, Action("click", ids["Bob"])).ok
    after_type = observe(page)
    change = describe_change(obs, after_type)
    assert 'value is now "ann"' in change and "checked" in change and len(change) <= 200
    assert execute(page, Action("click", ids["Submit"])).ok
    assert page.inner_text("#out") == "sent ann"
    assert page.eval_on_selector("#size", "e => e.value") == "L"
    assert execute(page, Action("scroll", text="down")).ok
    assert execute(page, Action("click", ids["Next page"])).ok
    after_nav = observe(page)
    assert "page2.html" in describe_change(after_type, after_nav)
    assert execute(page, Action("back")).ok
    assert page.url.endswith("form.html")


@pytest.mark.browser
def test_execute_errors_do_not_raise(page, form_url):
    page.goto(form_url)
    observe(page)
    res = execute(page, Action("click", 9999))
    assert not res.ok and res.error
    res = execute(page, Action("select", observe(page).elements[0].id, "nope"))
    assert not res.ok


def test_parse_action_variants():
    obs = _obs(1, 2)
    a = parse_action('Sure!\n```json\n{"thought": "x", "kind": "click", "id": 2}\n```', obs)
    assert (a.kind, a.id) == ("click", 2)
    a = parse_action('I will do {"kind": "type", "id": "1", "text": "hi"} now', obs)
    assert (a.kind, a.id, a.text) == ("type", 1, "hi")
    assert parse_action('{"kind": "done", "text": "42"}', obs).text == "42"


@pytest.mark.parametrize(
    "raw",
    [
        "no json here",
        '{"kind": "click", "id": 99}',
        '{"kind": "click"}',
        '{"kind": "type", "id": 1}',
        '{"kind": "dance"}',
        '{"kind": "click", "id": "abc"}',
    ],
)
def test_parse_action_invalid(raw):
    with pytest.raises(InvalidAction):
        parse_action(raw, _obs(1, 2))


def test_action_schema_has_dynamic_ids():
    s = action_schema(_obs(4, 7))
    assert s["properties"]["id"]["enum"] == [4, 7, None]
    assert list(s["properties"]) == ["kind", "id", "text", "thought"]
    assert s["required"] == ["kind", "id", "text", "thought"]


def test_describe_change_no_change_and_appear():
    a = _obs(1)
    assert describe_change(a, a) == "No visible change."
    b = _obs(1, 2, 3, 4, 5)
    msg = describe_change(a, b)
    assert "appeared" in msg.lower() and msg.endswith(".") and len(msg) <= 200


def test_ollama_uses_generate_with_format(monkeypatch):
    import httpx

    from pfadfinder.llm import OllamaLLM

    seen = {}

    def fake_post(url, json, timeout):
        seen.update(url=url, body=json)
        req = httpx.Request("POST", url)
        return httpx.Response(
            200,
            request=req,
            json={"response": "{}", "prompt_eval_count": 7, "eval_count": 3, "total_duration": 2e9},
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    res = OllamaLLM("m").complete("sys", "p", {"type": "object"})
    assert seen["url"].endswith("/api/generate")
    b = seen["body"]
    assert b["system"] == "sys" and b["prompt"] == "p" and b["format"] == {"type": "object"}
    assert b["think"] is False and b["options"]["num_predict"] == 320 and b["stream"] is False
    assert (res.text, res.prompt_tokens, res.completion_tokens, res.seconds) == ("{}", 7, 3, 2.0)


@pytest.mark.browser
def test_element_cap_is_reported_in_render(page):
    page.set_content(
        "<body>"
        + "".join(
            f'<button style="display:block;height:5px;padding:0">b{i}</button>' for i in range(90)
        )
        + "</body>"
    )
    obs = observe(page, max_elements=80)
    assert len(obs.elements) == 80 and obs.omitted == 10
    assert render(obs).splitlines()[-3] == "(10 more elements not shown — scroll)"
    assert observe(page, max_elements=100).omitted == 0


@pytest.mark.browser
def test_select_options_cap_60_with_more_marker(page):
    opts = "".join(f"<option>o{i}</option>" for i in range(70))
    page.set_content(f'<select aria-label="Big">{opts}</select>')
    el = observe(page).elements[0]
    assert len(el.options) == 61 and el.options[59] == "o59" and el.options[-1] == "+10 more"


@pytest.mark.browser
def test_select_matches_whitespace_normalised_label(page):
    page.set_content(
        '<select id="s" aria-label="Size"><option>Small</option>'
        "<option>Extra\n   Large</option></select>"
    )
    sid = observe(page).elements[0].id
    assert execute(page, Action("select", sid, "Extra   Large")).ok
    assert page.eval_on_selector("#s", "e => e.selectedIndex") == 1
    assert execute(page, Action("select", sid, "Small")).ok
    assert not execute(page, Action("select", sid, "Huge")).ok


@pytest.mark.browser
def test_js_handler_elements_found_via_pointer_cursor(page):
    from pathlib import Path

    from pfadfinder.actions import execute
    from pfadfinder.types import Action

    page.goto((Path(__file__).parent / "fixtures" / "js_clickable.html").as_uri())
    obs = observe(page)
    names = [(e.role, e.name) for e in obs.elements]
    assert ("clickable", "alpha") in names and ("clickable", "beta") in names
    assert not any(n == "plain text" for _, n in names)
    # the pointer span inside the button is not listed separately; the button is
    assert sum(1 for _, n in names if "inner" in n) == 1
    beta = next(e for e in obs.elements if e.name == "beta")
    assert execute(page, Action("click", beta.id)).ok
    assert page.inner_text("#out") == "picked beta"


@pytest.mark.browser
def test_miniwob_click_link_targets_are_observable(page):
    from pathlib import Path

    root = Path(".cache/miniwob-plusplus/miniwob/html/miniwob/click-link.html").resolve()
    if not root.exists():
        pytest.skip("MiniWoB++ not cached")
    page.goto(root.as_uri())
    page.evaluate("Math.seedrandom('100'); core.EPISODE_MAX_TIME=3600000; core.startEpisodeReal();")
    target = page.evaluate("core.getUtterance()").split('"')[1]
    assert any(e.name == target for e in observe(page).elements)


@pytest.mark.browser
def test_click_on_native_select_fails_loudly_with_options(page, form_url):
    from pfadfinder.actions import execute
    from pfadfinder.types import Action

    page.goto(form_url)
    sel = next(e for e in observe(page).elements if e.role == "combobox")
    res = execute(page, Action("click", sel.id))
    assert not res.ok and "use select" in res.error and sel.options[0] in res.error
