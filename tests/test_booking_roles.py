"""Exercise editor and reminder settings without sending notifications."""
import secrets
import os
import unittest
from unittest.mock import patch
from src import booking_app as app


class BookingRoles(unittest.TestCase):
    def setUp(self):
        self.client = app.app.test_client()
        self.password = secrets.token_urlsafe(24)

    def test_old_session_requires_new_login(self):
        with patch.object(app, "AVAILABILITY_PASSWORD", self.password):
            with self.client.session_transaction() as session:
                session["avail_ok"] = True
            self.assertFalse(self.client.get("/api/availability/me").json["authed"])
            login = self.client.post("/api/availability/login", json={"password": self.password})
            self.assertTrue(login.json["ok"])
            self.assertTrue(self.client.get("/api/availability/me").json["authed"])
            self.assertFalse(self.client.get("/api/manager/me").json["authed"])
            self.client.post("/api/availability/logout")
            self.assertFalse(self.client.get("/api/availability/me").json["authed"])

    def test_missing_editor_setting(self):
        with patch.object(app, "AVAILABILITY_PASSWORD", ""):
            with self.client.session_transaction() as session:
                session["availability_editor_v2"] = True
            self.assertFalse(self.client.get("/api/availability/me").json["authed"])
            self.assertEqual(self.client.post("/api/availability/login", json={}).status_code, 503)

    def test_separate_reminder_setting(self):
        with patch.dict(os.environ, REMINDER_SECRET=""), patch.object(
            app, "AVAILABILITY_PASSWORD", self.password
        ), patch.object(app.line_messaging, "is_configured", return_value=True), patch.object(
            app, "send_due_reminders", return_value=[]
        ) as send:
            path = "/tasks/send-reminders"
            headers = {"X-Reminder-Token": self.password}
            self.assertEqual(self.client.post(path, headers=headers).status_code, 401)
            send.assert_not_called()
            os.environ["REMINDER_SECRET"] = secrets.token_urlsafe(24)
            headers["X-Reminder-Token"] = os.environ["REMINDER_SECRET"]
            self.assertTrue(self.client.post(path, headers=headers).json["ok"])
            send.assert_called_once()
