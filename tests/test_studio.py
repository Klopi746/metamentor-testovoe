"""Local regressions for email sign-in, publication retries, and shared links."""
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch


class StudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        env = patch.dict(os.environ, {"STUDIO_DATA": folder.name, "STUDIO_ENV": "test"})
        env.start()
        cls.addClassCleanup(env.stop)
        from server.app import app
        cls.app = app

    def setUp(self):
        self.client = self.app.test_client()
        self.mailer = self.enterContext(patch("server.auth.deliver"))
        self.email = self._testMethodName + "@example.test"

    def login(self):
        self.assertEqual(self.client.post("/api/auth/code", json={"email": self.email}).status_code, 202)
        code = self.mailer.call_args.args[1]
        self.assertEqual(self.client.post("/api/auth/verify", json={"email": self.email, "code": code}).status_code, 200)

    def test_resend_returns_wait_and_preserves_first_code(self):
        self.client.post("/api/auth/code", json={"email": self.email})
        code = self.mailer.call_args.args[1]
        limited = self.client.post("/api/auth/code", json={"email": self.email})
        self.assertEqual(limited.status_code, 429)
        self.assertIn(int(limited.headers["Retry-After"]), range(1, 61))
        self.mailer.assert_called_once()
        self.assertEqual(self.client.post("/api/auth/verify", json={"email": self.email, "code": code}).status_code, 200)

    def test_publication_is_idempotent_under_concurrent_retry(self):
        self.login()
        payload = {"template": "trash-dash", "title": "Ночной забег", "config": {}, "publicationKey": "ab" * 16}
        cookie = self.client.get_cookie("studio_access").value

        def publish(_):
            client = self.app.test_client()
            client.set_cookie("studio_access", cookie)
            result = client.post("/api/games", json=payload)
            return result.status_code, result.json["slug"]

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(publish, range(2)))
        self.assertEqual(sorted(status for status, _ in results), [200, 201])
        self.assertEqual(results[0][1], results[1][1])
        self.assertEqual(len(self.client.get("/api/games").json["games"]), 1)
        self.assertEqual(self.client.post("/api/games", json={**payload, "title": "Другой забег"}).status_code, 409)
        del payload["publicationKey"]
        self.assertEqual(self.client.post("/api/games", json=payload).status_code, 201)

    def test_confirmed_logout_revokes_existing_session(self):
        self.login()
        self.assertEqual(self.client.get("/api/me").json["email"], self.email)
        old = self.client.get_cookie("studio_access").value
        self.assertEqual(self.client.post("/api/auth/logout", json={}).status_code, 200)
        self.assertEqual(self.client.post("/api/auth/refresh", json={}).status_code, 401)
        self.client.set_cookie("studio_access", old)
        self.assertEqual(self.client.get("/api/me").status_code, 401)

    def test_edit_existing_publication_keeps_embed_and_rejects_stale_changes(self):
        self.login()
        created = self.client.post("/api/games", json={"title": "Первая версия", "template": "trash-dash"}).json
        edit = "/api/games/" + created["slug"] + "/edit"
        original = self.client.get(edit).json
        payload = {"title": "Обновлённый забег", "config": {"character": "Rubbish Raccoon"}, "revision": original["revision"]}
        updated = self.client.post(edit, json=payload)
        self.assertEqual(updated.status_code, 200)
        self.assertNotEqual(updated.json["revision"], original["revision"])
        self.assertEqual(updated.json["play"], created["play"])
        self.assertEqual(updated.json["embed"], created["embed"])
        self.assertIn("Обновлённый забег", self.client.get(created["embed"]).get_data(as_text=True))
        self.assertEqual(self.client.post(edit, json=payload).status_code, 200)
        self.assertEqual(self.client.post(edit, json={**payload, "title": "Устаревшая копия"}).status_code, 409)
        self.assertEqual(len(self.client.get("/api/games").json["games"]), 1)
        self.assertEqual(self.client.post("/api/games/trash-dash/edit", json=payload).status_code, 404)
        self.client.post("/api/auth/logout", json={})
        self.assertEqual(self.client.post(edit, json=payload).status_code, 401)
        self.email = "other-owner@example.test"
        self.login()
        self.assertEqual(self.client.get(edit).status_code, 404)
        self.assertEqual(self.client.post(edit, json=payload).status_code, 404)

    def test_unknown_play_link_offers_a_return_to_studio(self):
        response = self.client.get("/play/missing-game")
        self.assertEqual(response.status_code, 404)
        self.assertIn("В конструктор", response.get_data(as_text=True))
        self.assertEqual(self.client.get("/api/missing-game").status_code, 404)
        self.assertTrue(self.client.get("/api/missing-game").is_json)
