# -*- coding: utf-8 -*-
import hashlib

import bcrypt


def test_bcrypt_password_accepted(monkeypatch: object) -> None:
    from mantenimiento_saas.auth import auth as auth_mod

    pw = "test-secret-xyz"
    h = bcrypt.hashpw(pw.encode("utf-8"), bcrypt.gensalt()).decode("ascii")
    fake_users = [
        {
            "username": "t1",
            "password_hash": h,
            "name": "T",
            "role": "viewer",
            "active": True,
        }
    ]

    monkeypatch.setattr(auth_mod, "_load_users", lambda: list(fake_users))

    u = auth_mod.check_login("t1", pw)
    assert u is not None
    assert u["username"] == "t1"


def test_legacy_sha256_still_works(monkeypatch: object) -> None:
    from mantenimiento_saas.auth import auth as auth_mod

    pw = "legacy-pass"
    sha = hashlib.sha256(pw.encode("utf-8")).hexdigest()
    fake_users = [
        {
            "username": "leg",
            "password_hash": sha,
            "name": "L",
            "role": "viewer",
            "active": True,
        }
    ]

    def fake_load():
        return list(fake_users)

    saved: list[list] = []

    def fake_save(users):
        saved.append(list(users))

    monkeypatch.setattr(auth_mod, "_load_users", fake_load)
    monkeypatch.setattr(auth_mod, "_save_users", fake_save)

    u = auth_mod.check_login("leg", pw)
    assert u is not None
    assert fake_users[0]["password_hash"].startswith("$2")
    assert saved, "debe persistir hash bcrypt tras login legado"
