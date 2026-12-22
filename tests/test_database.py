"""The private database: storage location, agents, and progress."""

import tempfile
import unittest
from pathlib import Path

from tests.support import load


class StorageLocationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.volume = Path(temporary.name) / "SyntheticVolume"
        self.volume.mkdir()

    def test_plain_folder_is_refused_because_it_is_not_encrypted(self):
        storage = load("storage")
        with self.assertRaises(storage.VolumeNotMounted):
            storage.private_database_path(self.volume)

    def test_missing_volume_is_refused_and_not_created(self):
        storage = load("storage")
        missing = self.volume / "missing"
        with self.assertRaises(storage.VolumeNotMounted):
            storage.private_database_path(missing)
        self.assertFalse(missing.exists())

    def test_mounted_volume_is_accepted(self):
        path = load("storage").private_database_path(self.volume, is_mounted=lambda _: True)
        self.assertEqual(path.parent, self.volume)


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "synthetic.db"

    def open(self):
        database = load("database").Database(self.path)
        self.addCleanup(database.close)
        return database

    def test_only_the_owner_can_read_the_file(self):
        self.open()
        self.assertEqual(self.path.stat().st_mode & 0o077, 0)

    def test_answers_and_progress_survive_reopening(self):
        first = self.open()
        agent_id = first.add_agent("Synthetic Agent")
        first.save_answer(agent_id, "problem", "Slow reviews")
        first.save_answer(agent_id, "platform", None)
        first.close()

        second = self.open()
        self.assertEqual(second.agent(agent_id)["problem"], "Slow reviews")
        self.assertEqual(second.completed(agent_id), {"problem", "platform"})

    def test_duplicate_names_are_refused(self):
        module, database = load("database"), self.open()
        database.add_agent("Synthetic Agent")
        with self.assertRaises(module.DuplicateAgent):
            database.add_agent("  synthetic agent ")
        self.assertEqual(len(database.agents()), 1)

    def test_unknown_fields_are_refused(self):
        database = self.open()
        agent_id = database.add_agent("Synthetic Agent")
        with self.assertRaises(ValueError):
            database.save_answer(agent_id, "name = 'x' --", "bad")

    def test_text_is_stored_as_text_and_never_run(self):
        database = self.open()
        hostile = "x'); DROP TABLE agents; --"
        agent_id = database.add_agent(hostile)
        self.assertEqual(database.agent(agent_id)["name"], hostile)

    def test_employer_and_client_agents_default_to_generalize(self):
        database = self.open()
        for context, expected in (("employer", "generalize"), ("client", "generalize"),
                                  ("personal", None)):
            agent_id = database.add_agent(f"Agent {context}")
            database.save_answer(agent_id, "context", context)
            self.assertEqual(database.agent(agent_id)["confidentiality"], expected)

    def test_reopening_clears_old_answers_and_keeps_a_history(self):
        database = self.open()
        agent_id = database.add_agent("Synthetic Agent")
        database.save_answer(agent_id, "stage", "pilot")
        database.save_answer(agent_id, "result_evidence", "old.csv")

        database.reopen(agent_id, ("stage", "result_evidence"))

        self.assertIsNone(database.agent(agent_id)["result_evidence"])
        self.assertEqual(database.completed(agent_id), set())
        self.assertEqual(database.history(agent_id)[0]["stage"], "pilot")


if __name__ == "__main__":
    unittest.main()
