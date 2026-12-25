import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app import QuestionRequest, ask_question


class FakeMongo:
    def create_session(self, username):
        self.username = username
        return "session-1"


class FakeChatbot:
    def __init__(self):
        self.mongo = FakeMongo()
        self.ask_arguments = None

    def ask(self, session_id, question):
        self.ask_arguments = (session_id, question)
        return {"answer": "Câu trả lời"}


class ApiTests(unittest.TestCase):
    def test_ask_question_uses_chatbot_service(self):
        chatbot = FakeChatbot()

        with patch("app.get_chatbot", return_value=chatbot):
            response = ask_question(QuestionRequest(question="Câu hỏi thử"))

        self.assertEqual(response.question, "Câu hỏi thử")
        self.assertEqual(response.answer, "Câu trả lời")
        self.assertEqual(chatbot.mongo.username, "api_client")
        self.assertEqual(chatbot.ask_arguments, ("session-1", "Câu hỏi thử"))

    def test_ask_question_rejects_empty_input(self):
        with self.assertRaises(HTTPException) as error:
            ask_question(QuestionRequest(question="  "))

        self.assertEqual(error.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
