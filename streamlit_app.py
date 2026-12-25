import random

import streamlit as st

from database import LegalChatDB
from core_service import LegalChatbotCore


st.set_page_config(page_title="Chatbot pháp luật", page_icon="⚖")
st.title("Chatbot tư vấn pháp luật")
st.markdown(
    """
    <style>
    section[data-testid="stSidebar"] {
        anchor-name: --sidebar-edge;
    }

    div[data-testid="stMainBlockContainer"] {
        padding-bottom: 8rem !important;
    }

    .st-key-folder-picker {
        position: fixed !important;
        left: max(1rem, calc((100vw - 48rem) / 2 + 1rem)) !important;
        bottom: 3.8rem !important;
        width: 10rem !important;
        z-index: 1001 !important;
    }

    div[data-testid="stChatInput"] {
        width: calc(100% - 11rem) !important;
        margin-left: 11rem !important;
    }

    @media (min-width: 601px) {
        .stApp:has(section[data-testid="stSidebar"][data-collapsed="false"])
        .st-key-folder-picker {
            left: calc(anchor(--sidebar-edge right) + 1rem) !important;
        }

        .stApp:has(section[data-testid="stSidebar"][data-collapsed="false"])
        div[data-testid="stChatInput"] {
            position: fixed !important;
            left: calc(anchor(--sidebar-edge right) + 12rem) !important;
            right: 1rem !important;
            bottom: 3.5rem !important;
            width: auto !important;
            margin: 0 !important;
        }
    }

    @media (max-width: 600px) {
        .st-key-folder-picker {
            width: 6.25rem !important;
        }

        div[data-testid="stChatInput"] {
            width: calc(100% - 7rem) !important;
            margin-left: 7rem !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

TOPICS = {
    "land": {
        "label": "Đất đai",
        "icon": "🏠",
        "questions": [
            "Tôi cần giấy tờ gì khi làm thủ tục chuyển nhượng đất?",
            "Tranh chấp ranh giới đất nên giải quyết thế nào?",
            "Làm sao để xin cấp lại giấy chứng nhận quyền sử dụng đất?",
            "Điều kiện tách thửa đất hiện nay là gì?",
            "Mua đất bằng giấy viết tay có rủi ro gì?",
            "Tôi có thể khiếu nại quyết định thu hồi đất ở đâu?",
        ],
    },
    "labor": {
        "label": "Lao động",
        "icon": "👷",
        "questions": [
            "Người lao động được nghỉ phép năm bao nhiêu ngày?",
            "Tôi cần làm gì nếu công ty chậm trả lương?",
            "Nghỉ việc cần báo trước bao lâu?",
            "Làm thêm giờ được trả lương như thế nào?",
            "Thử việc tối đa được kéo dài bao lâu?",
            "Khi nào người lao động được hưởng trợ cấp thôi việc?",
        ],
    },
    "family": {
        "label": "Hôn nhân",
        "icon": "💍",
        "questions": [
            "Thủ tục đăng ký kết hôn cần những giấy tờ gì?",
            "Khi ly hôn, tài sản chung được chia thế nào?",
            "Cha mẹ có quyền và nghĩa vụ gì với con sau ly hôn?",
            "Một người có thể tự yêu cầu ly hôn không?",
            "Thủ tục nhận con nuôi trong nước gồm những gì?",
            "Tài sản được tặng riêng trong hôn nhân có phải chia không?",
        ],
    },
    "business": {
        "label": "Doanh nghiệp",
        "icon": "🏢",
        "questions": [
            "Cần chuẩn bị gì để đăng ký thành lập doanh nghiệp?",
            "Doanh nghiệp nhỏ cần thực hiện nghĩa vụ thuế nào?",
            "Làm sao để thay đổi địa chỉ trụ sở công ty?",
            "Công ty trách nhiệm hữu hạn có thể có bao nhiêu thành viên?",
            "Hộ kinh doanh có cần đăng ký kinh doanh không?",
            "Thủ tục tạm ngừng hoạt động doanh nghiệp như thế nào?",
        ],
    },
    "civil": {
        "label": "Dân sự",
        "icon": "📄",
        "questions": [
            "Hợp đồng vay tiền viết tay có giá trị không?",
            "Tôi cần làm gì khi cho mượn tiền nhưng không được trả?",
            "Di chúc cần đáp ứng điều kiện gì?",
            "Người chưa đủ 18 tuổi có được ký hợp đồng không?",
            "Tôi phải làm gì nếu mua hàng nhưng không được giao?",
            "Bồi thường thiệt hại ngoài hợp đồng được tính thế nào?",
        ],
    },
    "traffic": {
        "label": "Giao thông",
        "icon": "🚦",
        "questions": [
            "Tôi cần làm gì sau khi xảy ra va chạm giao thông?",
            "Đi xe máy cần mang theo giấy tờ gì?",
            "Làm sao để tra cứu và nộp phạt giao thông?",
            "Bị giữ xe do vi phạm thì cần làm thủ tục gì?",
            "Người đi bộ bị tai nạn giao thông được bồi thường không?",
            "Tôi có thể khiếu nại biên bản xử phạt giao thông không?",
        ],
    },
}


@st.cache_resource
def get_database():
    return LegalChatDB()


@st.cache_resource
def get_chatbot():
    return LegalChatbotCore()


try:
    database = get_database()
except Exception as error:
    st.error(f"Không thể kết nối MongoDB: {error}")
    st.stop()


def refresh_topic_samples(topic_id):
    seen_samples = st.session_state.setdefault("seen_samples", {})
    already_seen = seen_samples.get(topic_id, [])
    available = [
        question for question in TOPICS[topic_id]["questions"]
        if question not in already_seen
    ]
    if len(available) < 3:
        already_seen = []
        available = TOPICS[topic_id]["questions"]

    samples = random.sample(available, 3)
    seen_samples[topic_id] = already_seen + samples
    st.session_state["topic_samples"] = samples
    st.session_state["sample_revision"] = (
        st.session_state.get("sample_revision", 0) + 1
    )


def create_chat(topic_id=None):
    topic = TOPICS.get(topic_id)
    title = f"{topic['icon']} {topic['label']}" if topic else None
    st.session_state.session_id = database.create_user_session(
        st.session_state.username,
        st.session_state.user_id,
        title=title,
        topic=topic_id,
    )
    st.session_state.current_topic = topic_id
    st.session_state.pop("pending_question", None)
    st.session_state.pop("chat_error", None)
    if topic_id:
        refresh_topic_samples(topic_id)


def open_chat(chat):
    st.session_state.session_id = chat["session_id"]
    st.session_state.current_topic = chat.get("topic")
    st.session_state.pop("pending_question", None)
    st.session_state.pop("chat_error", None)
    if chat.get("topic") in TOPICS:
        refresh_topic_samples(chat["topic"])
    st.rerun()


def delete_chat(session_id):
    database.delete_account_session(st.session_state.user_id, session_id)
    if st.session_state.get("session_id") == session_id:
        remaining_chats = [
            chat for chat in chats if chat["session_id"] != session_id
        ]
        if remaining_chats:
            active_chat = remaining_chats[0]
            st.session_state.session_id = active_chat["session_id"]
            st.session_state.current_topic = active_chat.get("topic")
        else:
            st.session_state.pop("session_id", None)
            st.session_state.current_topic = None
        st.session_state.pop("pending_question", None)
        st.session_state.pop("chat_error", None)
    st.session_state["chat_notice"] = "Đã xóa cuộc trò chuyện khỏi lịch sử."


if "user_id" not in st.session_state:
    login_tab, register_tab = st.tabs(["Đăng nhập", "Đăng ký"])

    with login_tab:
        username = st.text_input("Tên đăng nhập", key="login_name")
        password = st.text_input("Mật khẩu", type="password", key="login_password")
        if st.button("Đăng nhập"):
            if database.login_user(username, password):
                user_id = database.get_user_id(username)
                st.session_state.username = username.strip()
                st.session_state.user_id = user_id
                st.session_state.session_id = database.create_user_session(
                    username.strip(), user_id
                )
                st.session_state.current_topic = None
                st.rerun()
            else:
                st.error("Sai tên đăng nhập hoặc mật khẩu.")

    with register_tab:
        username = st.text_input("Tên đăng nhập", key="register_name")
        password = st.text_input(
            "Mật khẩu (ít nhất 8 ký tự)", type="password", key="register_password"
        )
        confirm = st.text_input("Nhập lại mật khẩu", type="password")
        if st.button("Tạo tài khoản"):
            if len(password) < 8:
                st.error("Mật khẩu phải có ít nhất 8 ký tự.")
            elif password != confirm:
                st.error("Hai mật khẩu không khớp.")
            elif database.register_user(username, password):
                st.success("Tạo tài khoản thành công. Hãy đăng nhập.")
            else:
                st.error("Tên đăng nhập đã tồn tại.")

    st.stop()


def show_chat_item(chat):
    chat_id = chat["session_id"]
    title = chat.get("title", "Cuộc trò chuyện")
    chat_button, delete_button = st.columns([5, 1])
    with chat_button:
        if st.button(title, key=f"open-{chat_id}", use_container_width=True):
            open_chat(chat)
    with delete_button:
        if st.button("×", key=f"delete-{chat_id}", help="Xóa cuộc trò chuyện"):
            try:
                delete_chat(chat_id)
            except Exception as error:
                st.error(f"Không thể xóa cuộc trò chuyện: {error}")
            else:
                st.rerun()


with st.sidebar:
    st.write(f"Xin chào, **{st.session_state.username}**")
    notice = st.session_state.pop("chat_notice", None)
    if notice:
        st.success(notice)
    if st.button("Cuộc trò chuyện mới", use_container_width=True):
        create_chat()
        st.rerun()

    st.subheader("Thư mục")
    with st.form("create-folder", clear_on_submit=True):
        folder_name = st.text_input("Tên thư mục")
        create_folder = st.form_submit_button("Tạo thư mục")
    if create_folder:
        try:
            folder_id = database.create_chat_folder(
                st.session_state.user_id, folder_name
            )
        except Exception as error:
            st.error(str(error))
        else:
            if folder_id is None:
                st.error("Bạn đã có thư mục cùng tên.")
            else:
                st.rerun()

    folders = database.get_account_folders(st.session_state.user_id)
    chats = database.get_account_sessions(st.session_state.user_id)
    folders_by_id = {folder["folder_id"]: folder for folder in folders}

    for folder in folders:
        folder_chats = [
            chat for chat in chats if chat.get("folder_id") == folder["folder_id"]
        ]
        with st.expander(f"📁 {folder['name']} ({len(folder_chats)})"):
            for chat in folder_chats:
                show_chat_item(chat)
            if st.button(
                "Xóa thư mục",
                key=f"delete-folder-{folder['folder_id']}",
            ):
                st.session_state["confirm_delete_folder"] = folder["folder_id"]
                st.rerun()
            if st.session_state.get("confirm_delete_folder") == folder["folder_id"]:
                st.caption("Thư mục sẽ bị xóa; các cuộc trò chuyện vẫn được giữ.")
                yes, no = st.columns(2)
                with yes:
                    if st.button("Xác nhận", key=f"confirm-folder-{folder['folder_id']}"):
                        database.delete_chat_folder(
                            st.session_state.user_id, folder["folder_id"]
                        )
                        st.session_state.pop("confirm_delete_folder", None)
                        st.rerun()
                with no:
                    if st.button("Hủy", key=f"cancel-folder-{folder['folder_id']}"):
                        st.session_state.pop("confirm_delete_folder", None)
                        st.rerun()

    unfiled_chats = [chat for chat in chats if not chat.get("folder_id")]
    with st.expander(f"Lịch sử ({len(unfiled_chats)})"):
        for chat in unfiled_chats:
            show_chat_item(chat)

    if st.button("Đăng xuất", use_container_width=True):
        st.session_state.clear()
        st.rerun()


session_id = st.session_state.get("session_id")
messages = database.get_messages(session_id) if session_id else []
for index, message in enumerate(messages):
    role = "user" if message["role"] == "user" else "assistant"
    with st.chat_message(role):
        st.markdown(message["content"])

    if role == "assistant":
        feedback = message.get("feedback")
        message_key = message.get("message_id", str(index))
        helpful, incorrect = st.columns(2)
        with helpful:
            if st.button(
                "👍 Hữu ích" if feedback != "helpful" else "✅ Hữu ích",
                key=f"helpful-{session_id}-{message_key}",
                disabled=feedback == "helpful",
            ):
                database.save_message_feedback(session_id, message, "helpful")
                st.rerun()
        with incorrect:
            if st.button(
                "👎 Chưa đúng" if feedback != "incorrect" else "✅ Chưa đúng",
                key=f"incorrect-{session_id}-{message_key}",
                disabled=feedback == "incorrect",
            ):
                database.save_message_feedback(session_id, message, "incorrect")
                st.rerun()


if st.session_state.get("pending_question"):
    st.warning("Câu hỏi chưa nhận được câu trả lời.")
    if st.session_state.get("chat_error"):
        st.error(st.session_state.chat_error)
    if st.button("Thử lại"):
        try:
            with st.chat_message("assistant"):
                st.write_stream(
                    get_chatbot().ask_stream(
                        session_id=session_id,
                        user_message=st.session_state.pending_question,
                        save_user_message=False,
                    )
                )
            st.session_state.pop("pending_question", None)
            st.session_state.pop("chat_error", None)
            st.rerun()
        except Exception as error:
            st.session_state.chat_error = str(error)


current_folder = next(
    (
        chat.get("folder_id")
        for chat in chats
        if session_id and chat["session_id"] == session_id
    ),
    None,
)
folder_options = [None] + [folder["folder_id"] for folder in folders]
with st.container(key="folder-picker"):
    selected_folder = st.selectbox(
        "Thư mục",
        folder_options,
        index=folder_options.index(current_folder)
        if current_folder in folder_options
        else 0,
        format_func=lambda value: (
            "Chưa xếp" if value is None else folders_by_id[value]["name"]
        ),
        key=f"folder-choice-{session_id or 'none'}",
        disabled=session_id is None,
    )
    if session_id and selected_folder != current_folder:
        database.move_session_to_folder(
            st.session_state.user_id, session_id, selected_folder
        )
        st.rerun()

question = st.chat_input("Nhập câu hỏi pháp luật...")

if not messages:
    st.caption("Chọn một chủ đề để bắt đầu cuộc trò chuyện:")
    topic_columns = st.columns(3)
    for index, (topic_id, topic) in enumerate(TOPICS.items()):
        with topic_columns[index % 3]:
            if st.button(
                f"{topic['icon']} {topic['label']}",
                key=f"topic-{topic_id}",
                use_container_width=True,
            ):
                create_chat(topic_id)
                st.rerun()

current_topic = st.session_state.get("current_topic")
if current_topic in TOPICS:
    topic = TOPICS[current_topic]
    samples = st.session_state.get("topic_samples")
    if not samples:
        refresh_topic_samples(current_topic)
        samples = st.session_state.topic_samples

    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.subheader(f"{topic['icon']} {topic['label']}", width="content")
        if st.button(
            "Làm mới",
            key=f"refresh-samples-{current_topic}-{st.session_state.get('sample_revision', 0)}",
        ):
            refresh_topic_samples(current_topic)
            st.rerun()

    st.write("Chatbot tư vấn luật. Bạn có thể bắt đầu bằng một câu hỏi mẫu:")
    question_columns = st.columns(2)
    for index, sample in enumerate(samples):
        with question_columns[index % 2]:
            if st.button(
                sample,
                key=(
                    f"sample-{current_topic}-"
                    f"{st.session_state.get('sample_revision', 0)}-{index}"
                ),
                use_container_width=True,
            ):
                question = sample

if question:
    try:
        if session_id is None:
            create_chat(st.session_state.get("current_topic"))
            session_id = st.session_state.session_id
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            st.write_stream(
                get_chatbot().ask_stream(
                    session_id=session_id,
                    user_message=question.strip(),
                )
            )
        st.session_state.pop("pending_question", None)
        st.session_state.pop("chat_error", None)
        st.rerun()
    except Exception as error:
        st.session_state.pending_question = question.strip()
        st.session_state.chat_error = str(error)
        st.rerun()
