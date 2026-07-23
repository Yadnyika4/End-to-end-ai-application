"""
app.py (Streamlit frontend)
---------------------------
Modern, dark-themed chat UI for the AI Application backend.

Features:
    - Sidebar: configurable API URL, PDF upload, summary style selector
    - Chat window with multi-turn history + typing animation
    - "Clear conversation" button
    - Robust error handling around every backend call
"""

import time
import uuid

import requests
import streamlit as st

# ---------------------------------------------------------------------------
# Page config + dark theme styling
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="AI Application | Chat & Document Assistant",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

DARK_CSS = """
<style>
    /* Overall app background */
    .stApp {
        background-color: #0e1117;
        color: #e6e6e6;
    }
    /* Sidebar */
    section[data-testid="stSidebar"] {
        background-color: #14171f;
        border-right: 1px solid #262b36;
    }
    /* Chat bubbles */
    .chat-bubble-user {
        background-color: #2563eb;
        color: white;
        padding: 12px 16px;
        border-radius: 16px 16px 4px 16px;
        margin: 6px 0;
        max-width: 80%;
        margin-left: auto;
        word-wrap: break-word;
    }
    .chat-bubble-assistant {
        background-color: #1f2430;
        color: #e6e6e6;
        padding: 12px 16px;
        border-radius: 16px 16px 16px 4px;
        margin: 6px 0;
        max-width: 80%;
        margin-right: auto;
        border: 1px solid #2b303c;
        word-wrap: break-word;
    }
    .chat-row { display: flex; width: 100%; }
    .chat-row-user { justify-content: flex-end; }
    .chat-row-assistant { justify-content: flex-start; }

    /* Headings */
    h1, h2, h3 { color: #f5f5f5; }

    /* Buttons */
    .stButton>button {
        background-color: #2563eb;
        color: white;
        border-radius: 8px;
        border: none;
        padding: 0.5rem 1rem;
        font-weight: 600;
    }
    .stButton>button:hover {
        background-color: #1d4ed8;
        color: white;
    }
    /* Status pill */
    .status-pill {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 600;
    }
    .status-ok { background-color: #14532d; color: #86efac; }
    .status-bad { background-color: #7f1d1d; color: #fca5a5; }
</style>
"""
st.markdown(DARK_CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Session state initialization
# ---------------------------------------------------------------------------
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []  # list of {"role": ..., "content": ...}
if "document_uploaded" not in st.session_state:
    st.session_state.document_uploaded = False
if "document_name" not in st.session_state:
    st.session_state.document_name = None
if "use_document_context" not in st.session_state:
    st.session_state.use_document_context = False


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("🤖 AI Application")
    st.caption("LLM chat + document assistant")

    st.subheader("⚙️ Configuration")
    api_url = st.text_input(
        "Backend API URL",
        value=st.session_state.get("api_url", "http://localhost:8000"),
        help="Base URL of the FastAPI backend.",
    )
    st.session_state.api_url = api_url.rstrip("/")

    # Health check pill
    try:
        resp = requests.get(f"{st.session_state.api_url}/health", timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            healthy = data.get("status") == "ok"
            pill_class = "status-ok" if healthy else "status-bad"
            st.markdown(
                f'<span class="status-pill {pill_class}">Backend: {data.get("status", "unknown")} '
                f'| {data.get("llm_provider", "?")}</span>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown('<span class="status-pill status-bad">Backend: unreachable</span>', unsafe_allow_html=True)
    except requests.exceptions.RequestException:
        st.markdown('<span class="status-pill status-bad">Backend: offline</span>', unsafe_allow_html=True)

    st.divider()

    st.subheader("📄 Upload PDF")
    uploaded_file = st.file_uploader("Choose a PDF file", type=["pdf"])
    if uploaded_file is not None and st.button("Upload & Process", use_container_width=True):
        with st.spinner("Extracting text from PDF..."):
            try:
                files = {"file": (uploaded_file.name, uploaded_file.getvalue(), "application/pdf")}
                params = {"session_id": st.session_state.session_id}
                r = requests.post(
                    f"{st.session_state.api_url}/upload", params=params, files=files, timeout=60
                )
                if r.status_code == 200:
                    data = r.json()
                    st.session_state.document_uploaded = True
                    st.session_state.document_name = data["filename"]
                    st.success(
                        f"Processed **{data['filename']}** "
                        f"({data['num_pages']} pages, {data['num_characters']} characters)."
                    )
                else:
                    st.error(f"Upload failed: {r.json().get('detail', r.text)}")
            except requests.exceptions.RequestException as exc:
                st.error(f"Could not reach backend: {exc}")

    if st.session_state.document_uploaded:
        st.info(f"📎 Active document: **{st.session_state.document_name}**")
        st.session_state.use_document_context = st.checkbox(
            "Answer chat questions using this document", value=st.session_state.use_document_context
        )

    st.divider()

    st.subheader("📝 Summarize Document")
    summary_style = st.radio(
        "Summary style",
        options=["short", "detailed", "bullet_points"],
        format_func=lambda x: {"short": "Short", "detailed": "Detailed", "bullet_points": "Bullet Points"}[x],
        horizontal=False,
    )
    if st.button("Generate Summary", use_container_width=True, disabled=not st.session_state.document_uploaded):
        with st.spinner(f"Generating {summary_style.replace('_', ' ')} summary..."):
            try:
                payload = {"session_id": st.session_state.session_id, "style": summary_style}
                r = requests.post(f"{st.session_state.api_url}/summarize", json=payload, timeout=60)
                if r.status_code == 200:
                    summary_text = r.json()["summary"]
                    st.session_state.chat_history.append(
                        {"role": "user", "content": f"[Summarize document — {summary_style} style]"}
                    )
                    st.session_state.chat_history.append({"role": "assistant", "content": summary_text})
                    st.rerun()
                else:
                    st.error(f"Summarization failed: {r.json().get('detail', r.text)}")
            except requests.exceptions.RequestException as exc:
                st.error(f"Could not reach backend: {exc}")

    st.divider()

    if st.button("🗑️ Clear Conversation", use_container_width=True):
        try:
            r = requests.post(
                f"{st.session_state.api_url}/clear-memory",
                json={"session_id": st.session_state.session_id},
                timeout=10,
            )
            if r.status_code == 200:
                st.session_state.chat_history = []
                st.success("Conversation cleared.")
                st.rerun()
            else:
                st.error(f"Failed to clear: {r.json().get('detail', r.text)}")
        except requests.exceptions.RequestException as exc:
            st.error(f"Could not reach backend: {exc}")

    st.caption(f"Session ID: `{st.session_state.session_id[:8]}...`")


# ---------------------------------------------------------------------------
# Main chat window
# ---------------------------------------------------------------------------
st.title("💬 Chat with AI")
st.caption("Multi-turn conversation, powered by LangChain + Gemini/OpenAI.")

chat_container = st.container()
with chat_container:
    for turn in st.session_state.chat_history:
        role = turn["role"]
        content = turn["content"]
        row_class = "chat-row-user" if role == "user" else "chat-row-assistant"
        bubble_class = "chat-bubble-user" if role == "user" else "chat-bubble-assistant"
        icon = "🧑" if role == "user" else "🤖"
        st.markdown(
            f'<div class="chat-row {row_class}">'
            f'<div class="{bubble_class}">{icon} {content}</div>'
            f"</div>",
            unsafe_allow_html=True,
        )

user_input = st.chat_input("Type your message...")

if user_input:
    st.session_state.chat_history.append({"role": "user", "content": user_input})

    with chat_container:
        st.markdown(
            f'<div class="chat-row chat-row-user">'
            f'<div class="chat-bubble-user">🧑 {user_input}</div></div>',
            unsafe_allow_html=True,
        )

        # Typing animation placeholder
        placeholder = st.empty()
        placeholder.markdown(
            '<div class="chat-row chat-row-assistant">'
            '<div class="chat-bubble-assistant">🤖 <i>typing...</i></div></div>',
            unsafe_allow_html=True,
        )

        try:
            payload = {
                "session_id": st.session_state.session_id,
                "message": user_input,
                "use_document_context": st.session_state.use_document_context,
            }
            r = requests.post(f"{st.session_state.api_url}/chat", json=payload, timeout=60)
            if r.status_code == 200:
                reply = r.json()["reply"]
            else:
                reply = f"⚠️ Error: {r.json().get('detail', r.text)}"
        except requests.exceptions.RequestException as exc:
            reply = f"⚠️ Could not reach backend: {exc}"

        # Simple simulated typing effect for the final answer
        typed_text = ""
        for chunk in reply.split(" "):
            typed_text += chunk + " "
            placeholder.markdown(
                f'<div class="chat-row chat-row-assistant">'
                f'<div class="chat-bubble-assistant">🤖 {typed_text}</div></div>',
                unsafe_allow_html=True,
            )
            time.sleep(0.02)

    st.session_state.chat_history.append({"role": "assistant", "content": reply})
    st.rerun()
