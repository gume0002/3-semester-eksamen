"""Unit-tests af login-hjælpefunktioner (FR-018–020, Constitution IV)."""

import unicodedata

import pytest

from app.services import auth
from app.services.errors import AccessDenied


def test_login_normaliseres_ens_ogsaa_med_aeoeaa():
    decomposed = unicodedata.normalize("NFD", "København@Danhostel.dk")
    assert auth.normalize_login(f"  {decomposed} ") == "københavn@danhostel.dk"


def test_password_hashes_med_argon2_og_verificeres():
    hashed = auth.hash_password("1234")
    assert hashed.startswith("$argon2")
    assert "1234" not in hashed
    assert auth._password_hash.verify("1234", hashed)
    assert not auth._password_hash.verify("4321", hashed)


def test_csrf_token_er_stabilt_pr_session_og_forskelligt_mellem_sessioner():
    assert auth.csrf_token_for("session-a") == auth.csrf_token_for("session-a")
    assert auth.csrf_token_for("session-a") != auth.csrf_token_for("session-b")


def test_csrf_afvises_hvis_det_mangler_eller_tilhoerer_en_anden_session():
    auth.verify_csrf("session-a", auth.csrf_token_for("session-a"))
    with pytest.raises(AccessDenied):
        auth.verify_csrf("session-a", None)
    with pytest.raises(AccessDenied):
        auth.verify_csrf("session-a", auth.csrf_token_for("session-b"))
