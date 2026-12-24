import hashlib
import os
import tempfile
import unittest
from datetime import timedelta
from unittest import mock

from fastapi.testclient import TestClient

from backend.app import main, store


def firmware_image(version, chip=5):
    header = bytearray(64)
    header[0], header[12], header[23] = 0xE9, chip, 1
    body = bytes(header) + f"MEDIDOR_FW_VERSION={version};".encode()
    return body + hashlib.sha256(body).digest()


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
        valid = {"height_cm": 180, "min_level_cm": 30, "max_level_cm": 160, "capacity_liters": 5000, "stale_minutes": 20, "air_temp_offset_c": -1.5}
        self.assertEqual(self.client.put("/api/settings", json=valid).status_code, 200)
        invalid = (
            {"min_level_cm": 160}, {"min_level_cm": -1}, {"max_level_cm": 181},
            {"height_cm": 521}, {"capacity_liters": 0}, {"stale_minutes": 0}, {"air_temp_offset_c": 10.1},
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

    def test_firmware_offer_and_download(self):
        headers = {"Authorization": f"Bearer {store.create_sensor('cisterna-1', 150.0)}"}
        image = firmware_image(3)
        self.assertEqual(store.publish_firmware(image), 3)

        def send(second, version=None):
            extra = {} if version is None else {"X-Firmware-Version": str(version)}
            instant = store.datetime(2026, 1, 1, 0, 0, second, tzinfo=store.timezone.utc)
            with mock.patch.object(store, "_now", return_value=instant):
                response = self.client.post(
                    "/api/readings", json={"distance_cm": 42.0}, headers={**headers, **extra}
                )
            self.assertEqual(response.status_code, 201)
            return response.headers.get("X-Firmware-Available")

        self.assertIsNone(send(1))
        self.assertEqual(send(2, 2), "3")
        self.assertIsNone(send(3, 3))
        self.assertIsNone(send(4, 4))
        self.assertEqual(store.get_sensor("cisterna-1")["firmware_version"], 4)

        self.assertEqual(self.client.get("/api/firmware/3").status_code, 401)
        self._register()
        self.assertEqual(self.client.get("/api/firmware/3").status_code, 401)
        download = self.client.get("/api/firmware/3", headers=headers)
        self.assertEqual(download.content, image)
        self.assertEqual(download.headers["x-md5"], hashlib.md5(image).hexdigest())
        self.assertEqual(self.client.get("/api/firmware/9", headers=headers).status_code, 404)

    def test_firmware_publish_rejects_bad_images(self):
        good = firmware_image(3)
        for name, image in {
            "vazio": b"", "outro chip": firmware_image(3, chip=9), "truncado": good[:-5],
            "corrompido": good[:70] + b"X" + good[71:], "grande": good + bytes(store.FIRMWARE_MAX_BYTES),
        }.items():
            with self.subTest(name), self.assertRaises(store.InvalidFirmwareError):
                store.publish_firmware(image)
        store.publish_firmware(good)
        with self.assertRaises(store.InvalidFirmwareError):
            store.publish_firmware(good)
        for version in (4, 5, 6):
            store.publish_firmware(firmware_image(version))
        self.assertIsNone(store.get_firmware(3))
        self.assertEqual(store.latest_firmware_version(), 6)

    def test_reading_without_token_rejected(self):
        response = self.client.post("/api/readings", json={"distance_cm": 42.0})
        self.assertEqual(response.status_code, 401)

    def test_chip_temperature_is_optional(self):
        headers = {"Authorization": f"Bearer {store.create_sensor('cisterna-1', 150.0)}"}
        self._register()
        bad = self.client.post("/api/readings", json={"distance_cm": 42.0, "chip_temp_c": 200}, headers=headers)
        self.assertEqual(bad.status_code, 422)
        good = self.client.post("/api/readings", json={"distance_cm": 42.0, "chip_temp_c": 27.3}, headers=headers)
        self.assertEqual(good.status_code, 201)
        self.assertEqual(self.client.get("/api/level").json()["chip_temp_c"], 27.3)

    def test_air_temperature_corrects_distance(self):
        headers = {"Authorization": f"Bearer {store.create_sensor('cisterna-1', 200.0)}"}
        self._register()

        def send(**extra):
            return self.client.post("/api/readings", json={"distance_cm": 150.0, **extra}, headers=headers)

        self.assertEqual(send(air_temp_c=200).status_code, 422)
        with mock.patch.object(store, "_now", return_value=store._now() - timedelta(minutes=5)):
            plain = send().json()
        self.assertEqual((plain["distance_cm"], plain["air_temp_c"]), (150.0, None))
        warm = send(air_temp_c=30.0).json()
        self.assertEqual(warm["distance_cm"], 152.54)  # 150 * sqrt(303.15 / 293.15)
        self.assertEqual(warm["level_cm"], 47.46)

        # O ajuste recalcula o historico; leitura sem termistor nao muda.
        settings = {**self.client.get("/api/settings").json(), "air_temp_offset_c": -10}
        self.assertEqual(self.client.put("/api/settings", json=settings).status_code, 200)
        points = self.client.get("/api/history").json()["points"]
        self.assertEqual([point["distance_cm"] for point in points], [150.0, 150.0])
        self.assertEqual(self.client.get("/api/level").json()["air_temp_c"], 20.0)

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
