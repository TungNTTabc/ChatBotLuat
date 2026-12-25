import os
from dotenv import load_dotenv
from database import LegalChatDB
from vector_db import LegalVectorDB
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

load_dotenv()

class LegalChatbotCore:
    def __init__(self):
        """Khởi tạo kết nối MongoDB, ChromaDB và Gemini LLM"""
        self.mongo = LegalChatDB()
        self.chroma = LegalVectorDB()
        
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError("Không tìm thấy GEMINI_API_KEY hoặc GOOGLE_API_KEY trong file .env")
        
        self.llm = ChatGoogleGenerativeAI(
            model="gemini-3.1-flash-lite",
            temperature=0.2,
            google_api_key=api_key,
        )

        template = (
            "Bạn là một Luật sư Trợ lý AI chuyên môn cao về pháp luật Việt Nam.\n"
            "Nhiệm vụ của bạn là giải thích, phân tích và tư vấn pháp lý cho người dùng.\n\n"
            "HƯỚNG DẪN TRẢ LỜI:\n"
            "1) Dựa vào các điều luật được cung cấp (nếu có) và kiến thức pháp luật Việt Nam để giải thích.\n"
            "2) Hãy diễn đạt, phân tích bằng lời văn của bạn một cách rõ ràng, mạch lạc, dễ hiểu (tránh sao chép nguyên văn từng câu chữ để không vi phạm bộ lọc trích dẫn).\n"
            "3) Chỉ ra các căn cứ pháp lý chính (tên luật, điều luật liên quan nếu biết) và đưa ra lời khuyên thực tế.\n\n"
            "--- CÁC ĐIỀU LUẬT THAM KHẢO ---\n"
            "{law_context}\n\n"
            "--- LỊCH SỬ TRÒ CHUYỆN GẦN ĐÂY ---\n"
            "{chat_history}\n\n"
            "Câu hỏi của người dùng: {user_message}\n\n"
            "Lời tư vấn pháp lý:"
        )
        self.prompt = ChatPromptTemplate.from_template(template)
        self.chain = self.prompt | self.llm | StrOutputParser()

    def _prepare_question(self, session_id, user_message, save_user_message):
        if save_user_message:
            self.mongo.add_message(session_id, "user", user_message)

        search_results = self.chroma.search_law(user_message, top_k=5)
        docs = search_results.get("documents", [[]])[0]
        law_context = "\n\n---\n\n".join(docs) if docs else (
            "Không tìm thấy điều luật phù hợp trong cơ sở dữ liệu."
        )

        all_messages = self.mongo.get_messages(session_id)
        if not save_user_message and (
            not all_messages
            or all_messages[-1].get("role") != "user"
            or all_messages[-1].get("content") != user_message
        ):
            self.mongo.add_message(session_id, "user", user_message)
            all_messages = self.mongo.get_messages(session_id)
        recent_messages = all_messages[-6:-1] if len(all_messages) > 1 else []
        chat_history = "\n".join(
            [
                f"{'Người dùng' if message.get('role') == 'user' else 'Trợ lý'}: "
                f"{message.get('content')}"
                for message in recent_messages
            ]
        ) if recent_messages else "Chưa có lịch sử trò chuyện trước đó."

        return {
            "law_context": law_context,
            "chat_history": chat_history,
            "user_message": user_message,
        }, bool(docs)

    def _get_fallback_answer(self, user_message):
        fallback_prompt = (
            "Hãy đóng vai luật sư tư vấn và giải thích ngắn gọn, dễ hiểu vấn đề "
            f"sau cho người dùng: '{user_message}'. Nêu rõ quyền lợi, nghĩa vụ "
            "và lời khuyên theo pháp luật Việt Nam."
        )
        answer = self.llm.invoke(fallback_prompt).content
        if isinstance(answer, list) and answer:
            answer = answer[0].get("text", "")
        return answer

    def ask(
        self,
        session_id: str,
        user_message: str,
        save_user_message: bool = True,
    ):
        inputs, has_law_context = self._prepare_question(
            session_id, user_message, save_user_message
        )
        bot_response = self.chain.invoke(inputs)
        if not bot_response or not bot_response.strip():
            bot_response = self._get_fallback_answer(user_message)

        self.mongo.add_message(session_id, "assistant", bot_response)

        return {
            "answer": bot_response,
            "has_law_context": has_law_context,
        }

    def ask_stream(
        self,
        session_id: str,
        user_message: str,
        save_user_message: bool = True,
    ):
        inputs, _ = self._prepare_question(
            session_id, user_message, save_user_message
        )
        response_parts = []
        for chunk in self.chain.stream(inputs):
            text = str(chunk)
            response_parts.append(text)
            yield text

        response = "".join(response_parts)
        if not response.strip():
            response = self._get_fallback_answer(user_message)
            if response:
                yield response

        self.mongo.add_message(session_id, "assistant", response)
