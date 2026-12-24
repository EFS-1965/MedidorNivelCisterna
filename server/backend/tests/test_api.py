import os
import tempfile
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from backend.app import main, store


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.previous_database_path = os.environ.get("MEDIDOR_DB_PATH")
        os.environ["MEDIDOR_DB_PATH"] = os.path.join(
            self.temporary_directory.name, "medidor.sqlite3"
        )
        store.initialize_database()
        self.client = TestClient(main.app)

    def tearDown(self):
        if self.previous_database_path is None:
            os.environ.pop("MEDIDOR_DB_PATH", None)
        else:
            os.environ["MEDIDOR_DB_PATH"] = self.previous_database_path
        self.temporary_directory.cleanup()

    def _register(self, username="elias", password="senha-segura-123"):
        store.create_user(username, password)
        return self._login(username, password)

    def _login(self, username="elias", password="senha-segura-123"):
        return self.client.post(
            "/api/auth/login", json={"username": username, "password": password}
        )

    def test_health_without_sensors(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")
        self.assertEqual(response.json()["sensors"], [])

    def test_register_login_and_session(self):
        response = self._register()
        self.assertEqual(response.status_code, 200)
        self.assertIn("medidor_user_session", response.cookies)
        self.assertEqual(response.json()["username"], "elias")

        bad = self._login(password="senha-errada")
        self.assertEqual(bad.status_code, 401)

        session = self.client.get("/api/auth/session")
        self.assertEqual(session.status_code, 200)
        self.assertEqual(session.json()["username"], "elias")

        logout = self.client.post("/api/auth/logout")
        self.assertEqual(logout.status_code, 204)
        self.assertEqual(self.client.get("/api/auth/session").status_code, 401)

    def test_session_cookie_uses_configured_path(self):
        with mock.patch.dict(os.environ, {"MEDIDOR_COOKIE_PATH": "/cisterna/"}):
            response = self._register()
            self.assertIn("Path=/cisterna/", response.headers["set-cookie"])
            logout = self.client.post("/api/auth/logout")
            self.assertIn("Path=/cisterna/", logout.headers["set-cookie"])

    def test_public_registration_is_closed(self):
        response = self.client.post(
            "/api/auth/register", json={"username": "aluno", "password": "senha-segura-123"}
        )
        self.assertIn(response.status_code, (404, 405))
        self.assertEqual(self._login("aluno").status_code, 401)

    def test_settings_require_login_and_validate(self):
        store.create_sensor("cisterna-1", 150.0)
        self.assertEqual(self.client.get("/api/settings").status_code, 401)
        self.assertEqual(self.client.put("/api/settings", json={}).status_code, 401)
        self._register()
        data = self.client.get("/api/settings").json()
        self.assertEqual((data["height_cm"], data["min_level_cm"], data["max_level_cm"]), (150.0, 0, 150.0))
        valid = {"height_cm": 180, "min_level_cm": 30, "max_level_cm": 160, "capacity_liters": 5000, "stale_minutes": 20}
        self.assertEqual(self.client.put("/api/settings", json=valid).status_code, 200)
        invalid = (
            {"min_level_cm": 160}, {"min_level_cm": -1}, {"max_level_cm": 181},
            {"height_cm": 521}, {"capacity_liters": 0}, {"stale_minutes": 0},
        )
        for change in invalid:
            with self.subTest(change):
                self.assertEqual(self.client.put("/api/settings", json={**valid, **change}).status_code, 422)
        self.assertEqual(self.client.get("/api/settings").json(), {"sensor_id": "cisterna-1", **valid})

    def test_reading_ingest_and_level_requires_auth(self):
        token = store.create_sensor("cisterna-1", 150.0)
        headers = {"Authorization": f"Bearer {token}"}
        response = self.client.post("/api/readings", json={"distance_cm": 42.0}, headers=headers)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["level_cm"], 108.0)

        unauthenticated = self.client.get("/api/level")
        self.assertEqual(unauthenticated.status_code, 401)

        self._register()
        level = self.client.get("/api/level")
        self.assertEqual(level.status_code, 200)
        self.assertEqual(level.json()["level_percent"], 72.0)
        history = self.client.get("/api/history")
        self.assertEqual(len(history.json()["points"]), 1)
        status = self.client.get("/api/status")
        self.assertEqual(status.json()["state"], "ok")

    def test_reading_without_token_rejected(self):
        response = self.client.post("/api/readings", json={"distance_cm": 42.0})
        self.assertEqual(response.status_code, 401)

    def test_reading_invalid_distance_returns_422(self):
        token = store.create_sensor("cisterna-1", 150.0)
        response = self.client.post(
            "/api/readings",
            json={"distance_cm": 999.0},
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(response.status_code, 422)

    def test_level_without_readings_returns_404(self):
        store.create_sensor("cisterna-1", 150.0)
        self._register()
        self.assertEqual(self.client.get("/api/level").status_code, 404)

    def test_status_reports_stale_sensor(self):
        token = store.create_sensor("cisterna-1", 150.0)
        sensor = store.find_sensor_by_token(token)
        store.insert_reading(sensor, 42.0)
        # Envelhece a leitura inserida diretamente no banco (received_at -1h).
        with store.connect() as connection:
            connection.execute(
                "UPDATE readings SET received_at = datetime('now', '-1 hours') "
                "WHERE sensor_id = 'cisterna-1'"
            )
        self._register()
        response = self.client.get("/api/status")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["state"], "stale")


if __name__ == "__main__":
    unittest.main()
