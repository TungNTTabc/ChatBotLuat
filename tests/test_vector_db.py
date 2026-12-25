import unittest

from vector_db import LegalVectorDB


class FailingCollection:
    def query(self, **kwargs):
        raise RuntimeError("database unavailable")


class LegalVectorDBTests(unittest.TestCase):
    def test_search_surfaces_collection_errors(self):
        vector_db = LegalVectorDB.__new__(LegalVectorDB)
        vector_db.collection = FailingCollection()

        with self.assertRaisesRegex(RuntimeError, "database unavailable"):
            vector_db.search_law("Câu hỏi")


if __name__ == "__main__":
    unittest.main()
