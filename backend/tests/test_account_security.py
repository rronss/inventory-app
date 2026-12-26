"""Passwords bcrypt can hash, sessions that end, sign-up that can be closed, and accounts that can be disabled."""
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from conftest import PASSWORD
from sqlalchemy import create_engine, text

from app import auth, main
from app.config import Settings, get_settings
from app.main import seed_admin
from app.security import ALGORITHM
from app.upgrade import add_missing_columns

HEBREW_40 = "א" * 40  # 40 characters, but 80 bytes: more than bcrypt hashes
HEBREW_36 = "א" * 36  # 72 bytes: the most it hashes
NEWCOMER = {"username": "visitor", "email": "visitor@example.com", "password": "long-enough-1"}


def settings(**values) -> Settings:
    return Settings(SECRET_KEY="x" * 40, _env_file=None, **values)


def bearer(response):
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def me(client, headers):
    return client.get("/api/auth/me", headers=headers).status_code


def sign_in(client, login, password=PASSWORD):
    return client.post("/api/auth/login", json={"login": login, "password": password})


def change_password(client, headers, current=PASSWORD, new="another-password"):
    body = {"current_password": current, "new_password": new}
    return client.post("/api/auth/password", json=body, headers=headers)


def change_email(client, headers, current=PASSWORD, email="new@example.com"):
    return client.post("/api/auth/email", json={"new_email": email, "current_password": current}, headers=headers)


# --- passwords longer than bcrypt hashes -------------------------------------------------------------------


def test_a_password_over_72_bytes_is_refused_wherever_one_is_set(client, as_admin, as_staff):
    refused = [
        client.post("/api/auth/register", json={**NEWCOMER, "password": HEBREW_40}),
        client.post("/api/users", json={**NEWCOMER, "password": HEBREW_40}, headers=as_admin),
        change_password(client, as_staff, new=HEBREW_40),
    ]
    assert [r.status_code for r in refused] == [422] * 3
    assert "72 bytes" in refused[0].text
    assert sign_in(client, "staff").status_code == 200  # the password was not changed


def test_a_password_of_exactly_72_bytes_works(client):
    assert client.post("/api/auth/register", json={**NEWCOMER, "password": HEBREW_36}).status_code == 201
    assert sign_in(client, "visitor", HEBREW_36).status_code == 200


def test_a_first_admin_password_over_72_bytes_is_refused_by_name(session, monkeypatch):
    first_admin = settings(ADMIN_EMAIL="boss@example.com", ADMIN_PASSWORD=HEBREW_40)
    monkeypatch.setattr(main, "get_settings", lambda: first_admin)
    with pytest.raises(RuntimeError, match="ADMIN_PASSWORD") as refused:
        seed_admin(session)
    assert HEBREW_40 not in str(refused.value)


# --- sessions ----------------------------------------------------------------------------------------------


def test_changing_the_password_ends_the_other_sessions(client, staff, as_staff):
    elsewhere = bearer(sign_in(client, "staff"))
    changed = change_password(client, as_staff)
    assert changed.status_code == 200
    assert me(client, as_staff) == 401 and me(client, elsewhere) == 401
    assert me(client, bearer(changed)) == 200  # whoever changed it stays signed in
    assert me(client, bearer(sign_in(client, "staff", "another-password"))) == 200


def test_a_token_from_before_versions_stays_good_until_the_password_changes(client, staff):
    expires = datetime.now(timezone.utc) + timedelta(minutes=5)
    old = jwt.encode({"sub": str(staff.id), "exp": expires}, get_settings().SECRET_KEY, algorithm=ALGORITHM)
    headers = {"Authorization": f"Bearer {old}"}
    assert me(client, headers) == 200
    assert change_password(client, headers).status_code == 200
    assert me(client, headers) == 401


def test_the_current_password_cannot_be_guessed_without_end(client, as_staff, as_admin):
    assert [change_password(client, as_staff, "wrong-password").status_code for _ in range(5)] == [400] * 5
    refused = change_password(client, as_staff)  # even with the right one
    assert refused.status_code == 429 and "15 minutes" in refused.json()["detail"]
    assert change_email(client, as_staff).status_code == 429  # one count for both forms
    assert change_email(client, as_admin).status_code == 204  # and one count per account


def test_the_right_current_password_clears_the_count(client, as_staff):
    for n in range(3):
        codes = [change_email(client, as_staff, "wrong-password").status_code for _ in range(4)]
        assert codes == [400] * 4
        assert change_email(client, as_staff, email=f"new{n}@example.com").status_code == 204


# --- closing sign-up ---------------------------------------------------------------------------------------


def test_sign_up_is_open_unless_closed(client):
    assert Settings(SECRET_KEY="x" * 40, _env_file=None).ALLOW_SIGNUP is True
    assert client.get("/api/auth/config").json()["allow_signup"] is True


def test_closed_sign_up_refuses_registering_but_admins_still_add_accounts(client, as_admin, monkeypatch):
    monkeypatch.setattr(auth, "get_settings", lambda: settings(ALLOW_SIGNUP=False))
    assert client.get("/api/auth/config").json()["allow_signup"] is False
    refused = client.post("/api/auth/register", json=NEWCOMER)
    assert refused.status_code == 403 and "closed" in refused.json()["detail"]
    assert sign_in(client, "visitor", NEWCOMER["password"]).status_code == 401
    assert client.post("/api/users", json=NEWCOMER, headers=as_admin).status_code == 201


# --- disabling an account ----------------------------------------------------------------------------------


def disabled(client, headers, person, method="put"):
    return getattr(client, method)(f"/api/users/{person.id}/disabled", headers=headers)


def test_a_disabled_account_is_signed_out_and_cannot_sign_in(client, staff, as_staff, as_admin):
    assert me(client, as_staff) == 200
    assert disabled(client, as_admin, staff).json()["is_active"] is False
    assert me(client, as_staff) == 401
    assert client.get("/api/items", headers=as_staff).status_code == 401
    refused = sign_in(client, "staff")
    assert refused.status_code == 403 and "disabled" in refused.json()["detail"]
    assert sign_in(client, "staff", "wrong-password").status_code == 401  # only the owner is told
    assert [u["is_active"] for u in client.get("/api/users", headers=as_admin).json()] == [True, False]


def test_an_enabled_account_signs_in_again_but_old_sessions_stay_ended(client, staff, as_staff, as_admin):
    disabled(client, as_admin, staff)
    assert disabled(client, as_admin, staff, "delete").json()["is_active"] is True
    assert me(client, as_staff) == 401
    assert me(client, bearer(sign_in(client, "staff"))) == 200


def test_who_may_disable_whom(client, admin, staff, as_staff, as_admin):
    assert disabled(client, as_staff, admin).status_code == 403
    assert client.put(f"/api/users/{admin.id}/disabled").status_code == 401
    assert disabled(client, as_admin, admin).status_code == 400  # so an admin who can sign in always remains
    assert disabled(client, as_admin, admin, "delete").status_code == 200
    assert client.put("/api/users/999/disabled", headers=as_admin).status_code == 404
    assert me(client, as_admin) == 200 and me(client, as_staff) == 200


def test_disabling_appears_in_both_logs_once(client, admin, staff, as_admin):
    def log(person):
        entries = client.get(f"/api/users/{person.id}/activity", headers=as_admin).json()
        return [(e["action"], e["detail"]) for e in entries]

    disabled(client, as_admin, staff)
    disabled(client, as_admin, staff)  # nothing changes, nothing is written
    sign_in(client, "staff")
    disabled(client, as_admin, staff, "delete")
    assert log(staff) == [
        ("account_enabled", "by admin"),
        ("sign_in_refused", "account disabled"),
        ("account_disabled", "by admin"),
    ]
    assert log(admin) == [("enabled_account", "staff"), ("disabled_account", "staff")]


# --- an existing database ----------------------------------------------------------------------------------


def test_accounts_from_before_keep_working_after_the_upgrade():
    engine = create_engine("sqlite://")
    with engine.begin() as db:
        db.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, role VARCHAR(20))"))
        db.execute(text("INSERT INTO users (id) VALUES (7)"))
    added = add_missing_columns(engine)
    assert "users.token_version" in added and "users.is_active" in added
    with engine.connect() as db:
        assert tuple(db.execute(text("SELECT token_version, is_active FROM users")).one()) == (0, 1)
