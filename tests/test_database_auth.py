import hashlib
import unittest
from types import SimpleNamespace

from database import LegalChatDB
from pymongo.errors import DuplicateKeyError


class MemoryCursor:
    def __init__(self, documents):
        self.documents = documents

    def sort(self, field, direction):
        self.documents = sorted(
            self.documents,
            key=lambda document: document.get(field),
            reverse=direction < 0,
        )
        return self

    def __iter__(self):
        return iter(self.documents)


class MemoryCollection:
    def __init__(self, unique_username=False):
        self.documents = []
        self.unique_username = unique_username

    def create_index(self, *args, **kwargs):
        return "username_1"

    def insert_one(self, document):
        if self.unique_username and "username" in document and self.find_one(
            {"username": document["username"]}
        ):
            raise DuplicateKeyError("duplicate username")
        saved_document = dict(document, _id=len(self.documents) + 1)
        self.documents.append(saved_document)

    def find_one(self, query):
        return next(
            (
                document
                for document in self.documents
                if all(document.get(key) == value for key, value in query.items())
            ),
            None,
        )

    def update_one(self, query, update):
        document = self.find_one(query)
        if document:
            document.update(update["$set"])

    def find(self, query):
        return MemoryCursor(
            [
                document
                for document in self.documents
                if all(document.get(key) == value for key, value in query.items())
            ]
        )


class RecordingCollection:
    def __init__(self, documents=None, deleted_count=1):
        self.documents = documents or []
        self.deleted_count = deleted_count

    def insert_one(self, document):
        self.documents.append(document)

    def find_one(self, query):
        return next(
            (
                document
                for document in self.documents
                if all(document.get(key) == value for key, value in query.items())
            ),
            None,
        )

    def update_one(self, query, update):
        self.query = query
        self.update = update
        return SimpleNamespace(matched_count=1)

    def delete_one(self, query):
        self.delete_query = query
        return SimpleNamespace(deleted_count=self.deleted_count)


class LegalChatDBAuthTests(unittest.TestCase):
    def setUp(self):
        self.database = LegalChatDB.__new__(LegalChatDB)
        self.database.users_col = MemoryCollection(unique_username=True)
        self.database.sessions_col = MemoryCollection()

    def test_registration_hashes_password_and_rejects_duplicate_username(self):
        self.assertTrue(self.database.register_user("alice", "securepass1"))
        stored_hash = self.database.users_col.documents[0]["password"]

        self.assertTrue(stored_hash.startswith("pbkdf2_sha256$"))
        self.assertNotEqual(stored_hash, "securepass1")
        self.assertFalse(self.database.register_user("alice", "anotherpass1"))

    def test_login_accepts_correct_password_only(self):
        self.database.register_user("alice", "securepass1")

        self.assertTrue(self.database.login_user("alice", "securepass1"))
        self.assertFalse(self.database.login_user("alice", "wrongpass"))

    def test_legacy_password_hash_is_upgraded_after_login(self):
        self.database.users_col.documents.append({
            "_id": 1,
            "username": "legacy",
            "password": hashlib.sha256(b"legacy-pass").hexdigest(),
        })

        self.assertTrue(self.database.login_user("legacy", "legacy-pass"))
        self.assertTrue(
            self.database.users_col.documents[0]["password"].startswith(
                "pbkdf2_sha256$"
            )
        )

    def test_account_sessions_are_separated_from_other_and_guest_sessions(self):
        self.database.create_user_session(
            "alice", "alice-id", title="🏠 Đất đai", topic="land"
        )
        self.database.create_user_session("bob", "bob-id")
        self.database.create_session("khach_hang")

        sessions = self.database.get_account_sessions("alice-id")

        self.assertEqual(len(sessions), 1)
        self.assertEqual(sessions[0]["username"], "alice")
        self.assertEqual(sessions[0]["user_id"], "alice-id")
        self.assertEqual(sessions[0]["title"], "🏠 Đất đai")
        self.assertEqual(sessions[0]["topic"], "land")

    def test_feedback_is_saved_to_the_selected_assistant_message(self):
        self.database.sessions_col = RecordingCollection()
        message = {
            "message_id": "answer-1",
            "role": "assistant",
            "content": "Câu trả lời",
        }

        self.database.save_message_feedback("session-1", message, "helpful")

        self.assertEqual(
            self.database.sessions_col.query["messages"],
            {
                "$elemMatch": {
                    "message_id": "answer-1",
                    "role": "assistant",
                }
            },
        )
        self.assertEqual(
            self.database.sessions_col.update,
            {"$set": {"messages.$.feedback": "helpful"}},
        )

    def test_feedback_rejects_unknown_value(self):
        self.database.sessions_col = RecordingCollection()

        with self.assertRaises(ValueError):
            self.database.save_message_feedback(
                "session-1", {"message_id": "answer-1"}, "unknown"
            )

    def test_chat_folders_can_be_created_and_assigned_to_owned_sessions(self):
        self.database.folders_col = RecordingCollection()
        self.database.sessions_col = RecordingCollection()

        folder_id = self.database.create_chat_folder("alice-id", "Công việc")
        self.database.move_session_to_folder(
            "alice-id", "session-1", folder_id
        )

        self.assertEqual(self.database.folders_col.documents[0]["name"], "Công việc")
        self.assertEqual(
            self.database.sessions_col.query,
            {"user_id": "alice-id", "session_id": "session-1"},
        )
        self.assertEqual(
            self.database.sessions_col.update,
            {"$set": {"folder_id": folder_id}},
        )

    def test_chat_cannot_be_assigned_to_another_users_folder(self):
        self.database.folders_col = RecordingCollection([
            {"user_id": "other-user", "folder_id": "private-folder"}
        ])
        self.database.sessions_col = RecordingCollection()

        with self.assertRaises(LookupError):
            self.database.move_session_to_folder(
                "alice-id", "session-1", "private-folder"
            )

    def test_deleting_chat_removes_the_account_owned_database_record(self):
        self.database.sessions_col = RecordingCollection()

        self.database.delete_account_session("alice-id", "session-1")

        self.assertEqual(
            self.database.sessions_col.delete_query,
            {"user_id": "alice-id", "session_id": "session-1"},
        )

    def test_deleting_missing_chat_reports_that_it_was_not_removed(self):
        self.database.sessions_col = RecordingCollection(deleted_count=0)

        with self.assertRaises(LookupError):
            self.database.delete_account_session("alice-id", "missing-session")


if __name__ == "__main__":
    unittest.main()