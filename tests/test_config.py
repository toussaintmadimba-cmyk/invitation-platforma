"""Configuration de la base : le pilote PostgreSQL doit être psycopg2.

Régression du 18/12/2026 : avec SQLAlchemy 2.1, une URL « postgresql:// »
sans pilote sélectionne psycopg (v3), absent du serveur → l'application
ne démarre pas.
"""
import unittest

from sqlalchemy import create_engine

from platform_app.config import normalize_database_url


class DatabaseUrlTests(unittest.TestCase):
    def test_render_urls_use_psycopg2(self):
        for raw in ("postgres://u:p@host:5432/db", "postgresql://u:p@host:5432/db"):
            url = normalize_database_url(raw)
            self.assertEqual(url, "postgresql+psycopg2://u:p@host:5432/db")
            # Aucun accès réseau : create_engine ne se connecte pas encore.
            engine = create_engine(url)
            self.assertEqual(engine.dialect.driver, "psycopg2")
            engine.dispose()

    def test_other_urls_unchanged(self):
        for raw in ("sqlite:///instance/app.db", "postgresql+psycopg2://u:p@h/db"):
            self.assertEqual(normalize_database_url(raw), raw)


if __name__ == "__main__":
    unittest.main()
