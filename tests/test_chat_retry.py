import unittest

from core_service import LegalChatbotCore


class MemoryMongo:
    def __init__(self):
        self.messages = []

    def add_message(self, session_id, role, content):
        self.messages.append({"role": role, "content": content})

    def get_messages(self, session_id):
        return list(self.messages)


class FakeChain:
    def __init__(self, response):
        self.response = response

    def invoke(self, inputs):
        if isinstance(self.response, Exception):
            raise self.response
        return self.response

    def stream(self, inputs):
        if isinstance(self.response, Exception):
            raise self.response
        yield self.response


class FakeVectorDB:
    def search_law(self, query, top_k):
        return {"documents": [["Điều luật tham khảo"]]}


class ChatRetryTests(unittest.TestCase):
    def setUp(self):
        self.chatbot = LegalChatbotCore.__new__(LegalChatbotCore)
        self.chatbot.mongo = MemoryMongo()
        self.chatbot.chroma = FakeVectorDB()
        self.chatbot.chain = FakeChain(RuntimeError("service unavailable"))

    def test_retry_does_not_duplicate_a_previously_saved_question(self):
        with self.assertRaisesRegex(RuntimeError, "service unavailable"):
            self.chatbot.ask("session-1", "Câu hỏi thử nghiệm")

        self.chatbot.chain = FakeChain("Câu trả lời")
        result = self.chatbot.ask(
            "session-1",
            "Câu hỏi thử nghiệm",
            save_user_message=False,
        )

        self.assertEqual(result["answer"], "Câu trả lời")
        self.assertEqual(
            self.chatbot.mongo.messages,
            [
                {"role": "user", "content": "Câu hỏi thử nghiệm"},
                {"role": "assistant", "content": "Câu trả lời"},
            ],
        )

    def test_retry_saves_question_if_it_was_not_saved_yet(self):
        self.chatbot.chain = FakeChain("Câu trả lời")

        self.chatbot.ask(
            "session-1",
            "Câu hỏi thử nghiệm",
            save_user_message=False,
        )

        self.assertEqual(
            self.chatbot.mongo.messages,
            [
                {"role": "user", "content": "Câu hỏi thử nghiệm"},
                {"role": "assistant", "content": "Câu trả lời"},
            ],
        )

    def test_streaming_saves_the_completed_answer(self):
        self.chatbot.chain = FakeChain("Câu trả lời")
        chunks = list(
            self.chatbot.ask_stream("session-1", "Câu hỏi thử nghiệm")
        )

        self.assertEqual(chunks, ["Câu trả lời"])
        self.assertEqual(
            self.chatbot.mongo.messages,
            [
                {"role": "user", "content": "Câu hỏi thử nghiệm"},
                {"role": "assistant", "content": "Câu trả lời"},
            ],
        )

    def test_streaming_retry_does_not_duplicate_saved_question(self):
        self.chatbot.chain = FakeChain(RuntimeError("service unavailable"))
        with self.assertRaisesRegex(RuntimeError, "service unavailable"):
            list(self.chatbot.ask_stream("session-1", "Câu hỏi thử nghiệm"))

        self.chatbot.chain = FakeChain("Câu trả lời")
        list(
            self.chatbot.ask_stream(
                "session-1",
                "Câu hỏi thử nghiệm",
                save_user_message=False,
            )
        )

        self.assertEqual(
            self.chatbot.mongo.messages,
            [
                {"role": "user", "content": "Câu hỏi thử nghiệm"},
                {"role": "assistant", "content": "Câu trả lời"},
            ],
        )


if __name__ == "__main__":
    unittest.main()
