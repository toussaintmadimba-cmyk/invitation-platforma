"""Limitation des tentatives répétées (connexion, mot de passe oublié).

Les compteurs sont stockés en base (table auth_attempt) et non en mémoire :
Gunicorn lance plusieurs processus, chacun avec sa propre mémoire, alors que
la base est partagée par tous.
"""
import hashlib
from dataclasses import dataclass
from datetime import timedelta
from typing import Iterable

from flask import current_app, request

from .. import db
from ..models import AuthAttempt, utcnow

# Au-delà de 24 h, les traces ne servent plus à rien : on les purge.
RETENTION = timedelta(hours=24)


@dataclass(frozen=True)
class Rule:
    """`limit` tentatives au maximum par clé sur la fenêtre `window`."""
    limit: int
    window: timedelta


# Connexion : on compte les échecs. Par email (attaque ciblée sur un compte)
# et par IP (essais sur de nombreux comptes depuis une même machine).
LOGIN_RULES = {"email": Rule(5, timedelta(minutes=15)), "ip": Rule(30, timedelta(minutes=15))}
# Mot de passe oublié : on compte chaque demande, pour éviter d'inonder une
# boîte mail ou de consommer le quota du service SMTP.
RESET_RULES = {"email": Rule(3, timedelta(hours=1)), "ip": Rule(10, timedelta(hours=1))}


def _hash(kind: str, value: str) -> str:
    # Le SECRET_KEY empêche de retrouver un email en calculant son empreinte.
    secret = str(current_app.config.get("SECRET_KEY", ""))
    raw = f"{secret}|{kind}|{value.strip().lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def client_ip() -> str:
    # En production, ProxyFix (voir create_app) remplace remote_addr par l'IP
    # transmise par le proxy de Render.
    return request.remote_addr or "unknown"


def _keys(email: str) -> dict:
    return {"email": _hash("email", email), "ip": _hash("ip", client_ip())}


def is_limited(scope: str, email: str, rules: dict) -> bool:
    if not current_app.config.get("RATE_LIMIT_ENABLED", True):
        return False
    now = utcnow()
    for kind, key in _keys(email).items():
        rule = rules[kind]
        count = AuthAttempt.query.filter(
            AuthAttempt.scope == scope,
            AuthAttempt.key_hash == key,
            AuthAttempt.created_at > now - rule.window,
        ).count()
        if count >= rule.limit:
            current_app.logger.warning("Limite de tentatives atteinte scope=%s type=%s", scope, kind)
            return True
    return False


def record(scope: str, email: str) -> None:
    now = utcnow()
    for key in _keys(email).values():
        db.session.add(AuthAttempt(scope=scope, key_hash=key, created_at=now))
    AuthAttempt.query.filter(AuthAttempt.created_at < now - RETENTION).delete(
        synchronize_session=False
    )
    db.session.commit()


def clear(scope: str, emails: Iterable[str]) -> None:
    """Efface les échecs d'un compte après une connexion réussie."""
    keys = [_hash("email", email) for email in emails]
    AuthAttempt.query.filter(
        AuthAttempt.scope == scope, AuthAttempt.key_hash.in_(keys)
    ).delete(synchronize_session=False)
    db.session.commit()
