import os
import hashlib
import hmac
import secrets
import uuid
from datetime import datetime
from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError


_PASSWORD_HASH_PREFIX = "pbkdf2_sha256"
_PASSWORD_HASH_ITERATIONS = 600_000

class LegalChatDB:
    def __init__(self):
        """Khởi tạo kết nối khi gọi class"""
        load_dotenv()
        mongo_uri = os.getenv("MONGODB_URI")
        if not mongo_uri:
            raise ValueError("Không tìm thấy MONGODB_URI trong .env")
        
        # Kết nối tới Atlas
        self.client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
        self.db = self.client["legal_chatbot_db"]
        self.users_col = self.db["users"]
        self.sessions_col = self.db["chat_sessions"]
        self.folders_col = self.db["chat_folders"]
        self.users_col.create_index("username", unique=True)
        self.folders_col.create_index(
            [("user_id", 1), ("name", 1)], unique=True
        )

    def _hash_password(self, password):
        salt = secrets.token_bytes(16)
        password_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            _PASSWORD_HASH_ITERATIONS,
        )
        return (
            f"{_PASSWORD_HASH_PREFIX}${_PASSWORD_HASH_ITERATIONS}"
            f"${salt.hex()}${password_hash.hex()}"
        )

    def _verify_password(self, password, stored_hash):
        if stored_hash.startswith(f"{_PASSWORD_HASH_PREFIX}$"):
            try:
                algorithm, iterations_text, salt_hex, digest_hex = stored_hash.split("$")
                iterations = int(iterations_text)
                salt = bytes.fromhex(salt_hex)
                expected_hash = bytes.fromhex(digest_hex)
                actual_hash = hashlib.pbkdf2_hmac(
                    "sha256",
                    password.encode("utf-8"),
                    salt,
                    iterations,
                )
            except (TypeError, ValueError):
                return False
            return algorithm == _PASSWORD_HASH_PREFIX and hmac.compare_digest(
                actual_hash, expected_hash
            )

        legacy_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()
        return hmac.compare_digest(stored_hash, legacy_hash)

    def register_user(self, username, password):
        """Tạo tài khoản mới; trả về False nếu tên đăng nhập đã tồn tại."""
        username = username.strip()
        if not username:
            raise ValueError("Tên đăng nhập không được để trống.")
        if len(username) > 50:
            raise ValueError("Tên đăng nhập không được dài quá 50 ký tự.")
        if len(password) < 8:
            raise ValueError("Mật khẩu cần có ít nhất 8 ký tự.")

        try:
            self.users_col.insert_one({
                "username": username,
                "password": self._hash_password(password),
                "created_at": datetime.now()
            })
        except DuplicateKeyError:
            return False
        return True

    def login_user(self, username, password):
        """Kiểm tra thông tin đăng nhập và nâng cấp hash cũ sau đăng nhập hợp lệ."""
        username = username.strip()
        if not username or not password:
            return False

        user = self.users_col.find_one({"username": username})
        if not user:
            return False

        stored_hash = user.get("password", "")
        if not isinstance(stored_hash, str) or not self._verify_password(
            password, stored_hash
        ):
            return False

        if not stored_hash.startswith(f"{_PASSWORD_HASH_PREFIX}$"):
            self.users_col.update_one(
                {"_id": user["_id"]},
                {"$set": {"password": self._hash_password(password)}},
            )
        return True

    def get_user_id(self, username):
        user = self.users_col.find_one({"username": username.strip()})
        return user.get("_id") if user else None

    def create_session(self, username):
        """Tạo phiên chat mới và trả về ID của phiên đó."""
        return self._create_session(username)

    def create_user_session(self, username, user_id, title=None, topic=None):
        """Tạo phiên chat gắn với tài khoản đã đăng nhập."""
        return self._create_session(username, user_id, title, topic)

    def _create_session(self, username, user_id=None, title=None, topic=None):
        session_id = str(uuid.uuid4())
        session = {
            "session_id": session_id,
            "username": username,
            "title": title or f"Trò chuyện ({datetime.now().strftime('%d/%m - %H:%M')})",
            "messages": [],
            "created_at": datetime.now()
        }
        if user_id is not None:
            session["user_id"] = user_id
        if topic is not None:
            session["topic"] = topic
        self.sessions_col.insert_one(session)
        return session_id

    def get_account_sessions(self, user_id):
        """Lấy các phiên chat thuộc chính xác tài khoản đã đăng nhập."""
        return list(self.sessions_col.find({"user_id": user_id}).sort("created_at", -1))

    def create_chat_folder(self, user_id, name):
        name = name.strip()
        if not name:
            raise ValueError("Tên thư mục không được để trống.")
        if len(name) > 50:
            raise ValueError("Tên thư mục không được dài quá 50 ký tự.")
        folder = {
            "folder_id": str(uuid.uuid4()),
            "user_id": user_id,
            "name": name,
            "created_at": datetime.now(),
        }
        try:
            self.folders_col.insert_one(folder)
        except DuplicateKeyError:
            return None
        return folder["folder_id"]

    def get_account_folders(self, user_id):
        return list(self.folders_col.find({"user_id": user_id}).sort("created_at", -1))

    def move_session_to_folder(self, user_id, session_id, folder_id=None):
        if folder_id is not None and not self.folders_col.find_one(
            {"user_id": user_id, "folder_id": folder_id}
        ):
            raise LookupError("Không tìm thấy thư mục của tài khoản này.")
        result = self.sessions_col.update_one(
            {"user_id": user_id, "session_id": session_id},
            {"$set": {"folder_id": folder_id}},
        )
        if result.matched_count == 0:
            raise LookupError("Không tìm thấy cuộc trò chuyện của tài khoản này.")

    def delete_account_session(self, user_id, session_id):
        result = self.sessions_col.delete_one(
            {"user_id": user_id, "session_id": session_id}
        )
        if result.deleted_count == 0:
            raise LookupError("Không tìm thấy cuộc trò chuyện của tài khoản này.")

    def delete_chat_folder(self, user_id, folder_id):
        folder = self.folders_col.find_one(
            {"user_id": user_id, "folder_id": folder_id}
        )
        if not folder:
            raise LookupError("Không tìm thấy thư mục của tài khoản này.")
        self.sessions_col.update_many(
            {"user_id": user_id, "folder_id": folder_id},
            {"$set": {"folder_id": None}},
        )
        self.folders_col.delete_one(
            {"user_id": user_id, "folder_id": folder_id}
        )

    def get_messages(self, session_id):
        """Lấy lịch sử tin nhắn của một phiên chat cụ thể."""
        session = self.sessions_col.find_one({"session_id": session_id})
        return session["messages"] if session else []

    def add_message(self, session_id, role, content):
        """Thêm một tin nhắn (user hoặc assistant) vào phiên chat."""
        msg = {
            "message_id": str(uuid.uuid4()),
            "role": role,
            "content": content,
            "timestamp": datetime.now(),
        }
        self.sessions_col.update_one(
            {"session_id": session_id},
            {"$push": {"messages": msg}}
        )
        return msg

    def save_message_feedback(self, session_id, message, feedback):
        """Lưu phản hồi cho một câu trả lời của trợ lý."""
        if feedback not in ("helpful", "incorrect"):
            raise ValueError("Phản hồi không hợp lệ.")
        if message.get("message_id"):
            message_match = {
                "message_id": message["message_id"],
                "role": "assistant",
            }
        else:
            message_match = {
                "timestamp": message["timestamp"],
                "content": message["content"],
                "role": "assistant",
            }

        result = self.sessions_col.update_one(
            {
                "session_id": session_id,
                "messages": {"$elemMatch": message_match},
            },
            {"$set": {"messages.$.feedback": feedback}},
        )
        if result.matched_count == 0:
            raise LookupError("Không tìm thấy câu trả lời để lưu phản hồi.")

if __name__ == "__main__":
    print("=" * 50)
    print("[*] DANG KIEM TRA KET NOI MONGODB...")
    print("=" * 50)
    try:
        db = LegalChatDB()
        db.client.admin.command("ping")
        print("[+] Ket noi MongoDB Atlas THANH CONG!")
        
        user_cnt = db.users_col.count_documents({})
        session_cnt = db.sessions_col.count_documents({})
        print(f"[i] So luong Users hien tai: {user_cnt}")
        print(f"[i] So luong Chat Sessions: {session_cnt}")
        
        latest_session = db.sessions_col.find_one(sort=[("created_at", -1)])
        if latest_session:
            print(f"[i] Phien chat gan nhat cua: {latest_session.get('username')}")
            print(f"[i] So tin nhan da luu: {len(latest_session.get('messages', []))}")
        print("=" * 50)
    except Exception as e:
        print(f"[-] Ket noi that bai: {e}")