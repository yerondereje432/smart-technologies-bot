import tempfile
import unittest
from pathlib import Path

from bot import Database


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Database(str(Path(self.temp.name) / "test.db"))
        self.db.initialize()
        self.db.register(101, "learner", "Ada")

    def tearDown(self):
        self.temp.cleanup()

    def test_register_and_daily_limit_are_atomic(self):
        for remaining in (2, 1, 0):
            allowed, actual = self.db.reserve_question(101, 3)
            self.assertTrue(allowed)
            self.assertEqual(actual, remaining)
        self.assertEqual(self.db.reserve_question(101, 3), (False, 0))

    def test_refund_restores_one_question(self):
        self.db.reserve_question(101, 1)
        self.assertEqual(self.db.reserve_question(101, 1), (False, 0))
        self.db.refund_question(101)
        self.assertEqual(self.db.reserve_question(101, 1), (True, 0))

    def test_conversation_is_bounded_and_clearable(self):
        for number in range(25):
            self.db.add_turn(101, "user", f"message {number}")
        history = self.db.history(101, 30)
        self.assertEqual(len(history), 20)
        self.assertEqual(history[-1]["content"], "message 24")
        self.db.clear_history(101)
        self.assertEqual(self.db.history(101), [])

    def test_quiz_and_premium_profile_data(self):
        self.db.record_quiz(101, True)
        self.db.record_quiz(101, False)
        self.assertEqual(self.db.user(101)["quiz_correct"], 1)
        self.assertEqual(self.db.user(101)["quiz_total"], 2)
        self.assertTrue(self.db.premium(101, 30))
        self.assertEqual(self.db.reserve_question(101, 1), (True, -1))
        self.assertTrue(self.db.premium(101, 0))
        self.assertFalse(self.db.user(101)["is_premium"])

    def test_language_and_feedback(self):
        self.db.set_language(101, "am")
        self.db.save_feedback(101, 5, "Great")
        self.assertEqual(self.db.user(101)["language"], "am")
        with self.db.connect() as connection:
            feedback = connection.execute("SELECT * FROM feedback").fetchone()
        self.assertEqual(feedback["rating"], 5)


if __name__ == "__main__":
    unittest.main()
