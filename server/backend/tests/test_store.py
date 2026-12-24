import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

from backend.app import store


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.previous_database_path = os.environ.get("MEDIDOR_DB_PATH")
        os.environ["MEDIDOR_DB_PATH"] = os.path.join(
            self.temporary_directory.name, "medidor.sqlite3"
        )
        store.initialize_database()

    def tearDown(self):
        if self.previous_database_path is None:
            os.environ.pop("MEDIDOR_DB_PATH", None)
        else:
            os.environ["MEDIDOR_DB_PATH"] = self.previous_database_path
        self.temporary_directory.cleanup()

    def test_password_hash_does_not_store_plain_text(self):
        encoded = store.hash_password("senha-segura-123")
        self.assertNotIn("senha-segura-123", encoded)
        self.assertTrue(store.verify_password_hash("senha-segura-123", encoded))
        self.assertFalse(store.verify_password_hash("errada", encoded))

    def test_user_registration_and_session(self):
        user_id = store.create_user("elias", "senha-segura-123")
        self.assertEqual(user_id, 1)
        result = store.authenticate_user("elias", "senha-segura-123")
        self.assertIsNotNone(result)
        user, raw_token = result
        self.assertEqual(user["username"], "elias")
        session = store.get_session(raw_token)
        self.assertEqual(session["username"], "elias")
        store.delete_session(raw_token)
        self.assertIsNone(store.get_session(raw_token))
        self.assertIsNone(store.authenticate_user("elias", "senha-errada"))

    def test_duplicate_username_rejected(self):
        store.create_user("elias", "senha-segura-123")
        with self.assertRaises(store.DuplicateUserError):
            store.create_user("ELIAS", "outra-senha-123")

    def test_sensor_token_and_reading_roundtrip(self):
        token = store.create_sensor("cisterna-1", 150.0)
        sensor = store.find_sensor_by_token(token)
        self.assertIsNotNone(sensor)
        self.assertEqual(sensor["sensor_id"], "cisterna-1")
        self.assertIsNone(store.find_sensor_by_token("token-errado"))

        reading = store.insert_reading(sensor, 25.8)
        self.assertEqual(reading["distance_cm"], 25.8)
        self.assertEqual(reading["level_cm"], 124.2)
        self.assertEqual(reading["level_percent"], 82.8)
        latest = store.latest_reading(sensor)
        self.assertEqual(latest["level_cm"], 124.2)

    def test_level_clamped_at_zero(self):
        token = store.create_sensor("cisterna-1", 150.0)
        sensor = store.find_sensor_by_token(token)
        reading = store.insert_reading(sensor, 520.0)
        self.assertEqual(reading["level_cm"], 0.0)
        self.assertEqual(reading["level_percent"], 0.0)

    def test_settings_change_level_calculation(self):
        token = store.create_sensor("cisterna-1", 150.0)
        store.insert_reading(store.find_sensor_by_token(token), 80.0)
        sensor = store.update_settings(
            "cisterna-1", height_cm=180.0, min_level_cm=30.0, max_level_cm=160.0,
            capacity_liters=8000.0, stale_minutes=15,
        )
        reading = store.latest_reading(sensor)
        self.assertEqual(reading["level_cm"], 100.0)
        self.assertEqual(reading["level_percent"], 62.5)
        self.assertEqual(reading["volume_liters"], 5000.0)
        self.assertEqual(reading["level_state"], "normal")
        self.assertEqual(store.insert_reading(sensor, 160.0, datetime(2026, 1, 1, tzinfo=timezone.utc))["level_state"], "low")
        high = store.insert_reading(sensor, 10.0, datetime(2026, 1, 2, tzinfo=timezone.utc))
        self.assertEqual((high["level_state"], high["level_percent"]), ("high", 100.0))

    def test_old_database_gains_settings_columns(self):
        with store.connect() as connection:
            connection.executescript(
                "DROP TABLE readings; DROP TABLE sensors;"
                "CREATE TABLE sensors (id INTEGER PRIMARY KEY, sensor_id TEXT NOT NULL UNIQUE,"
                " token_hash TEXT NOT NULL UNIQUE, height_cm REAL NOT NULL,"
                " created_at TEXT NOT NULL, last_received_at TEXT);"
                "CREATE TABLE readings (id INTEGER PRIMARY KEY, sensor_id TEXT NOT NULL,"
                " distance_cm REAL NOT NULL, measured_at TEXT NOT NULL, received_at TEXT NOT NULL,"
                " UNIQUE(sensor_id, measured_at));"
                "INSERT INTO sensors VALUES (1, 'antigo', 'x', 150.0, '2026-01-01T00:00:00Z', NULL);"
            )
        store.initialize_database()
        store.initialize_database()
        sensor = store.get_sensor("antigo")
        self.assertEqual((sensor["min_level_cm"], sensor["max_level_cm"], sensor["stale_minutes"]), (0, 150.0, 10))
        self.assertIsNone(store.insert_reading(sensor, 50.0)["chip_temp_c"])

    def test_set_password_closes_sessions(self):
        store.create_user("elias", "senha-segura-123")
        _, raw = store.authenticate_user("elias", "senha-segura-123")
        self.assertTrue(store.set_password("elias", "senha-nova-1234"))
        self.assertIsNone(store.get_session(raw))
        self.assertIsNone(store.authenticate_user("elias", "senha-segura-123"))
        self.assertIsNotNone(store.authenticate_user("elias", "senha-nova-1234"))
        self.assertFalse(store.set_password("ninguem", "senha-nova-1234"))

    def test_invalid_distance_rejected(self):
        token = store.create_sensor("cisterna-1", 150.0)
        sensor = store.find_sensor_by_token(token)
        for bad in (0, -1, 520.1):
            with self.assertRaises(store.InvalidReadingError):
                store.insert_reading(sensor, bad)

    def test_history_filters_to_last_24_hours(self):
        token = store.create_sensor("cisterna-1", 150.0)
        sensor = store.find_sensor_by_token(token)
        now = datetime.now(timezone.utc)
        store.insert_reading(sensor, 100.0, measured_at=now - timedelta(seconds=5))
        store.insert_reading(sensor, 42.0, measured_at=now)
        with store.connect() as connection:
            connection.execute(
                "UPDATE readings SET received_at = ? WHERE distance_cm = 100.0",
                (store._iso(datetime.now(timezone.utc) - timedelta(hours=25)),),
            )
        points = store.history(sensor)
        self.assertEqual(len(points), 1)
        self.assertEqual(points[0]["distance_cm"], 42.0)


if __name__ == "__main__":
    unittest.main()
