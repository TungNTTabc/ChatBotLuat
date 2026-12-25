# Chatbot tư vấn pháp luật

Ứng dụng Python gồm giao diện Streamlit, API FastAPI và chế độ chat trên terminal.

## Yêu cầu

- Python 3.11
- Pipenv
- Gemini API key
- MongoDB connection URI
- Cơ sở dữ liệu Chroma đã nạp dữ liệu luật để bật tra cứu văn bản

## Cài đặt

```powershell
pip install pipenv
pipenv install
Copy-Item .env.example .env
```

Điền `GEMINI_API_KEY` và `MONGODB_URI` trong `.env`. Không đưa file `.env` lên GitHub.
`CHROMA_DB_PATH` mặc định là `./chroma_db`; có thể đổi sang đường dẫn tới bộ dữ liệu
Chroma đã được nạp. Dữ liệu chỉ mục, tài liệu luật và cơ sở dữ liệu cục bộ không nằm
trong kho mã nguồn.

## Chạy

Giao diện web:

```powershell
pipenv run streamlit run streamlit_app.py
```

API:

```powershell
pipenv run uvicorn app:app --reload
```

Terminal:

```powershell
pipenv run python main.py
```

Chạy kiểm thử:

```powershell
pipenv run python -m unittest discover -s tests
```
