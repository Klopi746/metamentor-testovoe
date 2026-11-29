"""Check the manager journey against a local Playkit and Mailpit instance.

python tests/browser_studio.py --origin http://127.0.0.1:8381 --mailpit http://127.0.0.1:8382
Requires Python Playwright and its Chromium browser.
"""
import argparse
import json
import re
import time
from urllib.parse import urlsplit
from urllib.request import urlopen
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright


def local_origin(value):
    url = urlsplit(value)
    if url.scheme not in {"http", "https"} or url.hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise argparse.ArgumentTypeError("Use the local test instance and its Mailpit inbox.")
    return value.rstrip("/")


def inbox_json(url):
    with urlopen(url, timeout=5) as response:
        return json.load(response)


def email_code(mailpit, recipient):
    for _ in range(25):
        for message in inbox_json(mailpit + "/api/v1/messages")["messages"]:
            if any(address["Address"] == recipient for address in message["To"]):
                text = inbox_json(mailpit + "/api/v1/message/" + message["ID"])["Text"]
                return re.search(r"\b\d{6}\b", text).group()
        time.sleep(.2)
    raise AssertionError("The test inbox did not receive the sign-in code.")


def check(origin, mailpit, chromium=None):
    email = "playkit-" + uuid4().hex + "@example.test"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chromium)
        context = browser.new_context(locale="ru-RU")
        page = context.new_page()
        page.goto(origin)
        page.locator("#toTemplates").click()
        page.locator("#toEdit").click()
        page.locator("#gameTitle").fill("Первый забег")
        page.reload()
        expect(page.locator("#gameTitle")).to_have_value("Первый забег")
        def lose_publication_reply(route):
            assert route.fetch().status == 201
            route.abort()

        page.route("**/api/games", lose_publication_reply, times=1)
        page.locator("#publishGame").click()
        page.locator("[name=email]").fill(email)
        page.locator("#authSubmit").click()
        page.locator("[name=code]").fill(email_code(mailpit, email))
        page.locator("#authSubmit").click()
        expect(page.locator("#editStatus")).to_contain_text("связи")
        page.locator("#gameTitle").fill("Первый забег после обрыва")
        page.reload()
        page.locator("#publishGame").click()
        expect(page.locator("#editStatus")).to_contain_text("уже опубликована")
        expect(page.locator("#publishGame")).to_have_text("Сохранить изменения")
        page.locator("#publishGame").click()
        page.locator("#shareUrl").wait_for()
        url = page.locator("#shareUrl").input_value()
        embed = page.locator("#embedCode").input_value()

        page.locator("#libraryNav").click()
        page.get_by_role("button", name="Редактировать", exact=True).click()
        page.locator("#gameTitle").fill("Вечерний забег")
        page.locator('[value="Rubbish Raccoon"]').check()
        page.locator("#account").click()
        expect(page.locator("#confirmCancel")).to_be_focused()
        page.keyboard.press("Escape")
        expect(page.locator("#gameTitle")).to_have_value("Вечерний забег")
        assert context.request.get(origin + "/api/me").status == 200

        page.locator("#publishGame").click()
        expect(page.locator("#resultStep")).to_be_visible()
        expect(page.locator("#resultHeading")).to_have_text("Изменения сохранены")
        expect(page.locator("#shareUrl")).to_have_value(url)
        expect(page.locator("#embedCode")).to_have_value(embed)
        assert len(context.request.get(origin + "/api/games").json()["games"]) == 1
        assert "Вечерний забег" in context.request.get(url).text()
        assert "Вечерний забег" in context.request.get(re.search(r'src="([^"]+)"', embed).group(1)).text()
        player = context.new_page()
        player.goto(url)
        expect(player.locator("#stage iframe")).to_have_count(1)
        player.locator("#playerLogout").click()
        player.locator("#confirmCancel").click()
        expect(player.locator("#stage iframe")).to_have_count(1)
        player.locator("#playerLogout").click()
        player.locator("#confirmAccept").click()
        expect(player.locator("#playGate")).to_be_visible()
        expect(page.locator("#account")).to_have_text("Войти")
        assert context.request.get(origin + "/api/me").status == 401
        assert context.request.post(origin + "/api/auth/refresh", data={}).status == 401
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True, type=local_origin)
    parser.add_argument("--mailpit", required=True, type=local_origin)
    parser.add_argument("--chromium", help="Use an existing Chromium executable.")
    args = parser.parse_args()
    check(args.origin, args.mailpit, args.chromium)
    print("Manager journey passed.")
