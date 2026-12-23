import importlib
import json
import secrets

import pytest


@pytest.fixture
def booking_app(monkeypatch, tmp_path):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    module = importlib.import_module("src.booking_app")
    monkeypatch.setattr(module, "BOOKINGS_FILE", tmp_path / "reservations.json")
    monkeypatch.setattr(module, "_manager_login_attempts", {})
    return module


@pytest.fixture
def client(booking_app):
    return booking_app.app.test_client()


@pytest.fixture
def manager_password(monkeypatch):
    password = secrets.token_urlsafe(24)
    monkeypatch.setenv("MANAGER_PASSWORD", password)
    return password


def login(client, password, **kwargs):
    return client.post("/api/manager/login", json={"password": password}, **kwargs)


def test_bookings_require_manager_login(client, manager_password):
    assert client.get("/api/manager/bookings?month=2026-12").status_code == 401
    assert client.get("/api/manager/me").json == {"authed": False}
    page = client.get("/manager").get_data(as_text=True)
    assert 'id="manager-login"' in page
    assert 'id="month-grid"' not in page


def test_unset_manager_password_rejects_all_attempts(client, monkeypatch):
    monkeypatch.delenv("MANAGER_PASSWORD", raising=False)
    for password in ("", secrets.token_urlsafe(24), None):
        response = login(client, password)
        assert response.status_code == 401
        assert response.json == {"error": "管理者パスワードが未設定です"}
    assert "管理者パスワードが未設定です" in client.get("/manager").get_data(as_text=True)


def test_manager_password_and_logout(client, manager_password, booking_app, monkeypatch):
    monkeypatch.setattr(booking_app, "AVAILABILITY_PASSWORD", secrets.token_urlsafe(24))
    assert login(client, secrets.token_urlsafe(24)).status_code == 401
    assert login(client, manager_password).status_code == 200
    assert client.get("/api/manager/me").json == {"authed": True}
    assert client.get("/api/availability/me").json == {"authed": False}
    assert 'id="month-grid"' in client.get("/manager").get_data(as_text=True)

    with client.session_transaction() as session:
        session["availability_editor_v2"] = True
    assert client.post("/api/manager/logout").status_code == 200
    assert client.get("/api/manager/me").json == {"authed": False}
    assert client.get("/api/availability/me").json == {"authed": True}


def test_availability_session_cannot_read_manager_bookings(client, manager_password, booking_app, monkeypatch):
    monkeypatch.setattr(booking_app, "AVAILABILITY_PASSWORD", secrets.token_urlsafe(24))
    with client.session_transaction() as session:
        session["availability_editor_v2"] = True
    assert client.get("/api/manager/bookings?month=2026-12").status_code == 401


def test_bookings_return_month_in_jst_with_counts_and_sorted_slots(
    client, booking_app, manager_password, monkeypatch,
):
    first, second, no_bookings = "担当者A", "担当者B", "担当者C"
    monkeypatch.setattr(booking_app, "ALL_PEOPLE", [first, second, no_bookings])
    previous_member = "以前の担当者"
    entries = [
        ("late", second, "2026-12-31T23:30:00+09:00"),
        ("november", first, "2026-11-30T23:30:00+09:00"),
        ("night", previous_member, "2026-12-01T21:00:00+09:00"),
        ("early", first, "2026-11-30T15:00:00+00:00"),
        ("january", first, "2026-12-31T15:00:00+00:00"),
    ]
    booking_app.BOOKINGS_FILE.write_text(json.dumps([
        {"id": booking_id, "member": member, "slot": slot, "guest_name": "テストライバー",
         "created_at": "", "google_calendar_event_id": "", "reminder_sent_at": ""}
        for booking_id, member, slot in entries
    ]), encoding="utf-8")
    assert login(client, manager_password).status_code == 200

    response = client.get("/api/manager/bookings?month=2026-12")
    assert response.status_code == 200
    data = response.json
    assert data["bookings"] == [
        {"id": "early", "member": first, "date": "2026-12-01", "start": "00:00",
         "end": "00:30", "guest_name": "テストライバー"},
        {"id": "night", "member": previous_member, "date": "2026-12-01", "start": "21:00",
         "end": "21:30", "guest_name": "テストライバー"},
        {"id": "late", "member": second, "date": "2026-12-31", "start": "23:30",
         "end": "00:00", "guest_name": "テストライバー"},
    ]
    assert data["total"] == 3
    assert data["by_member"] == {
        first: 1, second: 1, no_bookings: 0, previous_member: 1,
    }


@pytest.mark.parametrize("month", ["", "2026-1", "2026-00", "2026-13", "2026-12-01", "0000-12", "２０２６-12"])
def test_invalid_month(client, manager_password, month):
    assert login(client, manager_password).status_code == 200
    response = client.get("/api/manager/bookings", query_string={"month": month})
    assert response.status_code == 400


def test_login_blocks_ip_for_15_minutes_after_sixth_failure(
    client, booking_app, manager_password, monkeypatch,
):
    now = 1000
    monkeypatch.setattr(booking_app, "monotonic", lambda: now)
    wrong_password = secrets.token_urlsafe(24)
    for _ in range(5):
        assert login(client, wrong_password).status_code == 401
    with booking_app.app.test_client() as same_ip:
        assert login(same_ip, manager_password).status_code == 200
    assert login(client, wrong_password).status_code == 429
    assert login(client, manager_password).status_code == 429
    with booking_app.app.test_client() as other:
        assert login(other, manager_password, environ_overrides={"REMOTE_ADDR": "192.0.2.1"}).status_code == 200

    now += 15 * 60 - 1
    assert login(client, manager_password).status_code == 429
    now += 1
    assert login(client, manager_password).status_code == 200


def test_login_failures_older_than_ten_minutes_do_not_count(
    client, booking_app, manager_password, monkeypatch,
):
    now = 1000
    monkeypatch.setattr(booking_app, "monotonic", lambda: now)
    wrong_password = secrets.token_urlsafe(24)
    for _ in range(5):
        assert login(client, wrong_password).status_code == 401
    now += 10 * 60
    assert login(client, wrong_password).status_code == 401
    assert login(client, manager_password).status_code == 200


def test_manager_headers_and_navigation(client, manager_password):
    login_page = client.get("/manager")
    assert '<meta name="robots" content="noindex">' in login_page.get_data(as_text=True)
    assert 'href="/manager"' in client.get("/availability").get_data(as_text=True)
    assert 'href="/manager"' not in client.get("/").get_data(as_text=True)

    for response in (
        login_page,
        client.get("/api/manager/bookings?month=2026-12"),
        login(client, manager_password),
        client.get("/manager"),
        client.get("/api/manager/me"),
        client.get("/api/manager/bookings?month=2026-12"),
        client.get("/api/manager/bookings?month=bad"),
        client.post("/api/manager/logout"),
        client.get("/api/manager/missing"),
    ):
        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["X-Robots-Tag"] == "noindex"


def test_bookings_include_discord_events_for_display_only(
    client, booking_app, manager_password, monkeypatch,
):
    import google_calendar

    calls = []

    def fake_list(time_min, time_max):
        calls.append((time_min, time_max))
        return [
            {"id": "a", "title": "定例ミーティング",
             "start": {"dateTime": "2026-12-03T11:00:00Z"},
             "end": {"dateTime": "2026-12-03T12:00:00Z"}},
            {"id": "b", "title": "年末合宿",
             "start": {"date": "2026-12-30"}, "end": {"date": "2027-01-02"}},
            {"id": "c", "title": "壊れた予定", "start": {}, "end": {}},
        ]

    monkeypatch.setattr(google_calendar, "list_discord_events", fake_list)
    assert login(client, manager_password).status_code == 200
    data = client.get("/api/manager/bookings?month=2026-12").json

    assert calls == [("2026-12-01T00:00:00+09:00", "2027-01-01T00:00:00+09:00")]
    assert data["discord_events"] == [
        {"date": "2026-12-03", "start": "20:00", "end": "21:00", "title": "定例ミーティング"},
        {"date": "2026-12-30", "start": "", "end": "", "title": "年末合宿"},
        {"date": "2026-12-31", "start": "", "end": "", "title": "年末合宿"},
    ]
    # 表示だけなので予約件数には数えない
    assert data["total"] == 0


def test_discord_events_empty_when_calendar_not_configured(monkeypatch):
    import google_calendar

    monkeypatch.delenv("DISCORD_EVENTS_CALENDAR_ID", raising=False)
    assert google_calendar.list_discord_events(
        "2026-12-01T00:00:00+09:00", "2027-01-01T00:00:00+09:00") == []
