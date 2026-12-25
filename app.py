from functools import lru_cache

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from core_service import LegalChatbotCore

app = FastAPI(
    title="Vietnamese Legal Chatbot API",
    description="RAG API tư vấn pháp luật Việt Nam sử dụng Google Gemini và ChromaDB",
    version="1.0.0",
)


class QuestionRequest(BaseModel):
    question: str


class AnswerResponse(BaseModel):
    question: str
    answer: str


@lru_cache(maxsize=1)
def get_chatbot():
    return LegalChatbotCore()


@app.get("/")
def read_root():
    return {"message": "Chatbot RAG API đang hoạt động. Truy cập /docs để xem Swagger UI."}


@app.post("/ask", response_model=AnswerResponse)
def ask_question(request: QuestionRequest):
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Câu hỏi không được để trống.")
    try:
        chatbot = get_chatbot()
        session_id = chatbot.mongo.create_session("api_client")
        result = chatbot.ask(session_id, request.question)
        return AnswerResponse(question=request.question, answer=result["answer"])
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)

