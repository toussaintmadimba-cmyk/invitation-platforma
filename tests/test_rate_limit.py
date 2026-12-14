"""Limitation des tentatives de connexion et de récupération de mot de passe."""
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from flask_migrate import downgrade, upgrade
from sqlalchemy import inspect

import test_password_reset_countdown as features
from platform_app import create_app, db
from platform_app.config import Config
from platform_app.models import AuthAttempt, utcnow
from platform_app.services import rate_limit


class RateLimitTests(unittest.TestCase):
    setUp = features.FeatureTests.setUp
    tearDown = features.FeatureTests.tearDown

    def login(self, password, email=None, ip="10.0.0.1"):
        return self.client.post(
            "/auth/login",
            data={"email": email or self.user.email, "password": password},
            environ_base={"REMOTE_ADDR": ip},
        )

    def test_account_locked_after_five_failures_even_with_right_password(self):
        for _ in range(5):
            self.assertEqual(self.login("mauvais").status_code, 302)
        blocked = self.login("old-password")
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("Trop de tentatives".encode(), blocked.data)
        # Personne n'est connecté : le tableau de bord renvoie vers la connexion.
        self.assertEqual(self.client.get("/client/dashboard").status_code, 302)

    def test_lock_expires_after_window(self):
        for _ in range(5):
            self.login("mauvais")
        past = utcnow() - timedelta(minutes=16)
        AuthAttempt.query.update({"created_at": past})
        db.session.commit()
        self.assertEqual(self.login("old-password").status_code, 302)
        self.assertEqual(self.client.get("/client/dashboard").status_code, 200)

    def test_success_clears_failures_for_account(self):
        for _ in range(4):
            self.login("mauvais")
        self.login("old-password")
        self.client.post("/auth/logout")
        for _ in range(4):
            self.assertEqual(self.login("mauvais").status_code, 302)

    def test_ip_limit_blocks_many_accounts_from_same_machine(self):
        for index in range(30):
            self.login("x", email=f"inconnu{index}@example.test", ip="10.0.0.9")
        self.assertEqual(self.login("old-password", ip="10.0.0.9").status_code, 429)
        # Une autre machine n'est pas pénalisée.
        self.assertEqual(self.login("old-password", ip="10.0.0.10").status_code, 302)

    def test_forgot_password_limited_without_revealing_accounts(self):
        with patch("platform_app.routes.auth.send_reset_email") as send:
            for email in (self.user.email, "inconnu@example.test"):
                for _ in range(3):
                    response = self.client.post("/auth/forgot-password", data={"email": email})
                    self.assertEqual(response.status_code, 302)
                self.assertEqual(
                    self.client.post("/auth/forgot-password", data={"email": email}).status_code,
                    429,
                )
            self.assertEqual(send.call_count, 3)

    def test_emails_are_never_stored_in_clear(self):
        self.login("mauvais")
        stored = [a.key_hash for a in AuthAttempt.query.all()]
        self.assertTrue(stored)
        for value in stored:
            self.assertNotIn("example", value)
            self.assertEqual(len(value), 64)

    def test_old_attempts_are_purged(self):
        db.session.add(AuthAttempt(scope="login", key_hash="0" * 64,
                                   created_at=utcnow() - timedelta(days=2)))
        db.session.commit()
        self.login("mauvais")
        self.assertEqual(AuthAttempt.query.filter_by(key_hash="0" * 64).count(), 0)

    def test_register_rejects_short_password(self):
        self.client.post("/auth/register",
                         data={"name": "N", "email": "nouveau@example.test", "password": "court"})
        from platform_app.models import User
        self.assertIsNone(User.query.filter_by(email="nouveau@example.test").first())


class AuthAttemptMigrationTests(unittest.TestCase):
    def test_upgrade_creates_table_and_downgrade_removes_it(self):
        with tempfile.TemporaryDirectory() as folder:
            url = "sqlite:///" + str(Path(folder) / "m.db").replace("\\", "/")
            with patch.object(Config, "SQLALCHEMY_DATABASE_URI", url):
                app = create_app()
            with app.app_context():
                upgrade()
                self.assertIn("auth_attempt", inspect(db.engine).get_table_names())
                downgrade(revision="7d3f4b2a91c8")
                self.assertNotIn("auth_attempt", inspect(db.engine).get_table_names())
                db.session.remove()
                db.engine.dispose()


class ProxyConfigTests(unittest.TestCase):
    def test_forwarded_ip_used_only_when_proxy_trusted(self):
        for trusted, expected in ((True, "203.0.113.7"), (False, "10.0.0.1")):
            with patch.object(Config, "SQLALCHEMY_DATABASE_URI", "sqlite:///:memory:"), \
                    patch.object(Config, "TRUST_PROXY", trusted):
                app = create_app()
            seen = {}

            @app.get("/ip-test")
            def ip_test():
                seen["ip"] = rate_limit.client_ip()
                return ""

            app.test_client().get("/ip-test", headers={"X-Forwarded-For": "203.0.113.7"},
                                  environ_base={"REMOTE_ADDR": "10.0.0.1"})
            self.assertEqual(seen["ip"], expected)


if __name__ == "__main__":
    unittest.main()
