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
        latest = store.latest_reading("cisterna-1", 150.0)
        self.assertEqual(latest["level_cm"], 124.2)

    def test_level_clamped_at_zero(self):
        token = store.create_sensor("cisterna-1", 150.0)
        sensor = store.find_sensor_by_token(token)
        reading = store.insert_reading(sensor, 520.0)
        self.assertEqual(reading["level_cm"], 0.0)
        self.assertEqual(reading["level_percent"], 0.0)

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
        points = store.history("cisterna-1", 150.0)
        self.assertEqual(len(points), 1)
        self.assertEqual(points[0]["distance_cm"], 42.0)


if __name__ == "__main__":
    unittest.main()
