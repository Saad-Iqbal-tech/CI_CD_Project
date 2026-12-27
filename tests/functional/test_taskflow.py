"""Functional tests: drive the real web page in a browser.

Each test creates its own uniquely named data and removes it afterwards.
"""
import json
import urllib.request
import uuid

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

CARD = '//li[@data-task-id][h3[text()="{}"]]'
ROW = '//tbody[@id="user-rows"]/tr[td[1][text()="{}"]]'


def wait(browser):
    return WebDriverWait(browser, 10)


def visible(browser, xpath):
    return wait(browser).until(EC.visibility_of_element_located((By.XPATH, xpath)))


def click(browser, selector):
    wait(browser).until(EC.element_to_be_clickable((By.CSS_SELECTOR, selector))).click()


def fill(browser, form, **fields):
    for name, value in fields.items():
        control = browser.find_element(By.CSS_SELECTOR, f'#{form} [name="{name}"]')
        if control.tag_name == "select":
            Select(control).select_by_visible_text(value)
        else:
            control.clear()
            control.send_keys(value)


def submit(browser, form):
    click(browser, f"#{form} [type=submit]")
    wait(browser).until(EC.invisibility_of_element_located((By.ID, form)))


def create_task(browser, title, **fields):
    click(browser, "#new-task")
    fill(browser, "task-form", title=title, **fields)
    submit(browser, "task-form")
    return visible(browser, CARD.format(title))


def create_user(browser, name, email, role="Tester"):
    click(browser, "#tab-users")
    click(browser, "#new-user")
    fill(browser, "user-form", name=name, email=email, role=role)
    submit(browser, "user-form")
    return visible(browser, ROW.format(name))


def api(base_url, method, path):
    with urllib.request.urlopen(urllib.request.Request(base_url + path, method=method)) as response:
        body = response.read()
        return json.loads(body) if body else None


@pytest.fixture
def unique(base_url):
    """A unique prefix; anything whose name starts with it is deleted afterwards."""
    prefix = f"selenium-{uuid.uuid4().hex[:8]}"
    yield prefix
    for path, field in (("/api/tasks", "title"), ("/api/users", "name")):
        for item in api(base_url, "GET", path):
            if item[field].startswith(prefix):
                api(base_url, "DELETE", f"{path}/{item['id']}")


def test_homepage_loads_without_errors(browser):
    assert browser.title == "TaskFlow"
    assert visible(browser, '//button[@id="new-task"]').is_displayed()
    wait(browser).until(lambda b: "answered by" in b.find_element(By.ID, "build-info").text)
    assert not browser.find_element(By.ID, "load-error").is_displayed()


def test_create_task_appears_in_its_lane(browser, unique):
    card = create_task(browser, unique, description="Made by Selenium", priority="High")
    assert "Made by Selenium" in card.text
    assert "High" in card.text
    assert card.find_element(By.XPATH, "..").get_attribute("data-lane") == "todo"


def test_task_is_retrieved_after_reload(browser, unique):
    create_task(browser, unique)
    browser.refresh()
    assert visible(browser, CARD.format(unique)).is_displayed()


def test_update_task(browser, unique):
    card = create_task(browser, unique)
    card.find_element(By.CSS_SELECTOR, ".edit").click()
    fill(browser, "task-form", title=f"{unique} edited", priority="Low")
    submit(browser, "task-form")
    assert "Low" in visible(browser, CARD.format(f"{unique} edited")).text
    assert not browser.find_elements(By.XPATH, CARD.format(unique))


def test_change_status_moves_task_and_updates_statistics(browser, base_url, unique):
    card = create_task(browser, unique)
    before = api(base_url, "GET", "/api/tasks/stats")["done"]
    Select(card.find_element(By.TAG_NAME, "select")).select_by_visible_text("Done")
    visible(browser, '//ul[@data-lane="done"]' + CARD.format(unique))
    wait(browser).until(lambda b: b.find_element(By.ID, "stat-done").text == str(before + 1))


def test_delete_task(browser, unique):
    card = create_task(browser, unique)
    card.find_element(By.CSS_SELECTOR, ".delete").click()
    click(browser, "#confirm-delete")
    wait(browser).until(EC.invisibility_of_element_located((By.XPATH, CARD.format(unique))))
    browser.refresh()
    visible(browser, '//button[@id="new-task"]')
    wait(browser).until(lambda b: "answered by" in b.find_element(By.ID, "build-info").text)
    assert not browser.find_elements(By.XPATH, CARD.format(unique))


def test_empty_title_is_refused(browser):
    click(browser, "#new-task")
    click(browser, "#task-form [type=submit]")
    assert "Enter a title" in visible(browser, '//form[@id="task-form"]/p[@role="alert"]').text


def test_create_user_and_assign_task(browser, unique):
    create_user(browser, unique, f"{unique}@example.com")
    click(browser, "#tab-tasks")
    card = create_task(browser, f"{unique} task", assigned_user_id=unique)
    assert unique in card.find_element(By.TAG_NAME, "dl").text


def test_edit_and_delete_user(browser, unique):
    row = create_user(browser, unique, f"{unique}@example.com")
    row.find_element(By.CSS_SELECTOR, ".edit").click()
    fill(browser, "user-form", role="Team lead")
    submit(browser, "user-form")
    wait(browser).until(lambda b: "Team lead" in b.find_element(By.XPATH, ROW.format(unique)).text)

    browser.find_element(By.XPATH, ROW.format(unique)).find_element(By.CSS_SELECTOR, ".delete").click()
    click(browser, "#confirm-delete")
    wait(browser).until(EC.invisibility_of_element_located((By.XPATH, ROW.format(unique))))
