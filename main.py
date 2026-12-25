import sys
from core_service import LegalChatbotCore

def main():
    print("CHATBOT AI TU VAN PHAP LUAT VIET NAM\n")
    try:
        print("[*] Dang khoi dong he thong")
        bot = LegalChatbotCore()
        print("[+] Khoi dong thanh cong!\n")
    except Exception as e:
        print(f"[-] Khoi dong that bai: {e}")
        sys.exit(1)

    # Dang nhap hoac chon ten nguoi dung
    username = input("Nhap ten cua ban (hoac nhan Enter de dung ten mac dinh): ").strip()
    if not username:
        username = "khach_hang"

    # Tao phien chat moi trong MongoDB
    session_id = bot.mongo.create_session(username)
    print(f"\n[+] Da khoi tao phien chat trong MongoDB...")
    print("Nhap cau hoi phap ly cua ban (go 'exit' hoac 'quit' de thoat):")

    while True:
        try:
            user_input = input(f"\n[{username}] Ban hoi: ").strip()
            if not user_input:
                continue
            if user_input.lower() in ["exit", "quit"]:
                print("\nCam on ban da su dung Tro ly AI Phap luat. Tam biet!")
                break

            print("\n[*] Dang tra cuu dieu luat va tao cau tra loi...")
            result = bot.ask(session_id=session_id, user_message=user_input)

            print(f"\n[Tro ly AI]:\n{result['answer']}\n")
            print("[+] Da luu cau hoi & cau tra loi vao MongoDB Atlas")

        except (KeyboardInterrupt, EOFError):
            print("\n\nDa thoat chuong trinh.")
            break
        except Exception as e:
            print(f"\n[!] Co loi xay ra: {e}")

if __name__ == "__main__":
    main()
#Khoi dong: .\.venv\Scripts\python.exe main.py
#.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py