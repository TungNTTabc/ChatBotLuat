import os
from dotenv import load_dotenv
import chromadb
import chromadb.utils.embedding_functions as embedding_functions

load_dotenv()

class LegalVectorDB:
    def __init__(self, db_path=None):
        if db_path is None:
            db_path = os.getenv("CHROMA_DB_PATH", "./chroma_db")
        self.db_path = db_path
        
        if not os.path.exists(db_path):
            print(f"\n[!] CẢNH BÁO: Chưa tìm thấy thư mục ChromaDB tại '{db_path}'.")
            print("    Hãy copy thư mục dữ liệu luật vào './chroma_db' hoặc chỉnh CHROMA_DB_PATH trong .env.\n")

        self.client = chromadb.PersistentClient(path=db_path)
        
        # Khai báo mô hình embedding tiếng Việt
        self.embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name="keepitreal/vietnamese-sbert"
        )
        
        self.collection = self.client.get_or_create_collection(
            name="langchain",
            embedding_function=self.embedding_fn
        )

    def search_law(self, query, top_k=5):
        """Lục tìm các điều luật sát nghĩa nhất"""
        return self.collection.query(
            query_texts=[query],
            n_results=top_k
        )
