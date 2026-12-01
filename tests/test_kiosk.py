import json
from pathlib import Path

import pytest

from pfadfinder.envs import kiosk

TASKS = {t["id"]: t for t in kiosk.load_tasks()}


def _start(page, task_id):
    return kiosk.reset(page, TASKS[task_id])


def _open_product(page, name):
    page.fill("#q", name)
    page.click("button[type=submit]")
    page.wait_for_url("**/index.html?*")
    page.click(f"a:text-is('{name}')")


def _add(page, name, size=None, colour=None, qty=1):
    _open_product(page, name)
    if size:
        page.select_option("#size", size)
    if colour:
        page.select_option("#colour", colour)
    page.fill("#qty", str(qty))
    page.click("#add")
    page.wait_for_selector("#msg.ok")


@pytest.mark.browser
@pytest.mark.parametrize("task_id", list(TASKS))
def test_check_false_on_fresh_state(page, task_id):
    _start(page, task_id)
    assert kiosk.success(page, TASKS[task_id]) is False


@pytest.mark.browser
def test_catalogue_pagination_and_search(page):
    page.goto((kiosk.SITE / "index.html").as_uri())
    assert page.locator("#results li").count() == 20
    assert "60 products" in page.inner_text("#count") and "page 1 of 3" in page.inner_text("#count")
    page.click("#pager >> text=3")
    assert page.locator("#results li").count() == 20
    assert page.locator("a:text-is('Summit Anorak')").count() == 1
    page.fill("#q", "rain")
    page.click("button[type=submit]")
    assert page.locator("#results li").count() == 4
    assert json.loads(page.evaluate("localStorage.kiosk"))["lastSearch"]["q"] == "rain"


@pytest.mark.browser
def test_solve_add_jacket(page):
    _start(page, "add-jacket")
    _add(page, "Trail Jacket", size="M")
    assert kiosk.success(page, TASKS["add-jacket"])


@pytest.mark.browser
def test_solve_far_page_anorak_via_pagination(page):
    _start(page, "far-page-anorak")
    page.click("#pager >> text=3")
    page.click("a:text-is('Summit Anorak')")
    page.select_option("#size", "L")
    page.click("#add")
    assert kiosk.success(page, TASKS["far-page-anorak"])


@pytest.mark.browser
def test_solve_search_boots_and_cheapest_rain(page):
    _start(page, "search-boots")
    page.fill("#q", "boot")
    page.select_option("#cat", "Shoes")
    page.click("button[type=submit]")
    page.wait_for_url("**/index.html?*")
    assert kiosk.success(page, TASKS["search-boots"])
    page.evaluate("localStorage.clear()")
    _start(page, "cheapest-rain")
    page.fill("#q", "rain")
    page.click("button[type=submit]")
    page.wait_for_url("**/index.html?*")
    page.click("a:text-is('Rain Pants')")
    page.click("#add")
    page.wait_for_selector("#msg.ok")
    assert kiosk.success(page, TASKS["cheapest-rain"])


@pytest.mark.browser
def test_solve_qty_edit_and_remove(page):
    _start(page, "tote-qty-edit")
    _add(page, "Canvas Tote", qty=3)
    page.goto((kiosk.SITE / "cart.html").as_uri())
    page.fill("input[type=number]", "2")
    page.click("button.update")
    assert kiosk.success(page, TASKS["tote-qty-edit"])

    _start(page, "remove-jacket")
    page.evaluate("localStorage.clear()")
    _add(page, "Trail Jacket", size="M")
    page.goto(kiosk.SITE.joinpath("index.html").as_uri())
    _add(page, "Alpine Backpack")
    page.goto((kiosk.SITE / "cart.html").as_uri())
    assert not kiosk.success(page, TASKS["remove-jacket"])
    page.click("button[aria-label='Remove Trail Jacket M']")
    assert kiosk.success(page, TASKS["remove-jacket"])


@pytest.mark.browser
def test_solve_order_with_validation(page):
    _start(page, "order-berlin")
    _add(page, "Trail Jacket", size="M", qty=2)
    page.goto((kiosk.SITE / "checkout.html").as_uri())
    page.click("#place")
    assert "enter your name" in page.inner_text("#e-name")
    page.fill("#name", "Anna Schmidt")
    page.fill("#email", "anna.schmidt@example")
    page.fill("#street", "Hauptstrasse 5")
    page.fill("#postcode", "1011")
    page.fill("#city", "Berlin")
    page.click("#place")
    assert "valid email" in page.inner_text("#e-email")
    assert "5 digits" in page.inner_text("#e-postcode")
    assert not kiosk.success(page, TASKS["order-berlin"])
    page.fill("#email", "anna.schmidt@example.com")
    page.fill("#postcode", "10115")
    page.click("#place")
    page.wait_for_url("**/confirmation.html*")
    assert "confirmed" in page.inner_text("#box")
    assert kiosk.success(page, TASKS["order-berlin"])
    assert Path(kiosk.SITE / "tasks.json").exists()


@pytest.mark.browser
def test_lax_shortcuts_now_fail(page):
    # adding 2 totes directly never went through qty 3 -> qty 2
    _start(page, "tote-qty-edit")
    _add(page, "Canvas Tote", qty=2)
    assert not kiosk.success(page, TASKS["tote-qty-edit"])
    # adding only the backpack skips the jacket add+remove path
    _start(page, "remove-jacket")
    page.evaluate("localStorage.clear()")
    _add(page, "Alpine Backpack")
    assert not kiosk.success(page, TASKS["remove-jacket"])
    # a hand-edited cart without the event log does not count either
    page.evaluate(
        "localStorage.kiosk = JSON.stringify({cart:[{id:1,name:'Alpine Backpack',"
        "size:'M',colour:'Green',qty:1,price:1}]})"
    )
    assert not kiosk.success(page, TASKS["remove-jacket"])


@pytest.mark.browser
def test_cart_must_contain_only_the_target(page):
    _start(page, "add-jacket")
    _add(page, "Alpine Backpack")
    page.goto((kiosk.SITE / "index.html").as_uri())
    _add(page, "Trail Jacket", size="M")
    assert not kiosk.success(page, TASKS["add-jacket"])


@pytest.mark.browser
def test_order_street_is_checked_and_normalised(page):
    _start(page, "order-berlin")
    _add(page, "Trail Jacket", size="M", qty=2)
    page.goto((kiosk.SITE / "checkout.html").as_uri())
    page.fill("#name", "Anna Schmidt")
    page.fill("#email", "anna.schmidt@example.com")
    page.fill("#street", "Nebenweg 9")
    page.fill("#postcode", "10115")
    page.fill("#city", "Berlin")
    page.click("#place")
    page.wait_for_url("**/confirmation.html*")
    assert not kiosk.success(page, TASKS["order-berlin"])
    page.evaluate(
        "var s = JSON.parse(localStorage.kiosk);"
        "s.orders[0].customer.street = '  hauptstrasse   5 ';"
        "localStorage.kiosk = JSON.stringify(s)"
    )
    assert kiosk.success(page, TASKS["order-berlin"])


@pytest.mark.browser
def test_event_log_records_events(page):
    _start(page, "tote-qty-edit")
    _add(page, "Canvas Tote", qty=3)
    log = json.loads(page.evaluate("localStorage['kiosk.log']"))
    assert [e["type"] for e in log] == ["search", "add"]
    assert log[1]["product"] == "Canvas Tote" and log[1]["qty"] == 3 and "ts" in log[1]
