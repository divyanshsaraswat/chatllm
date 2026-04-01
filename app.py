import streamlit as st
import requests
import json
import base64

# ─── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="ChatLLM",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ─── Cosmetic CSS only — theming is handled by .streamlit/config.toml ─────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

/* Apply Inter but explicitly exclude Material icon elements so their ligatures still render */
body, p, h1, h2, h3, h4, h5, h6, div, input, textarea, button, label, a {
    font-family: 'Inter', sans-serif !important;
}

/* Hide only Streamlit branding */
#MainMenu { visibility: hidden; }
footer { visibility: hidden; }
.stDeployButton { display: none !important; }

/* Limit main content width */
.main .block-container { max-width: 780px !important; margin: 0 auto !important; padding-bottom: 100px !important; }

/* Welcome screen */
.welcome-wrap { display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 80px 24px 40px; gap: 14px; text-align: center; }
.welcome-logo { font-size: 54px; }
.welcome-title { font-size: 26px; font-weight: 700; }
.welcome-sub { font-size: 14px; color: #888; max-width: 420px; line-height: 1.7; }

/* Chat text size */
[data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li { font-size: 15px !important; line-height: 1.75 !important; }

/* Green assistant avatar */
[data-testid="chatAvatarIcon-assistant"] { background: linear-gradient(135deg, #10a37f, #0a7d60) !important; border-radius: 6px !important; }

/* Code blocks */
[data-testid="stChatMessage"] code { border-radius: 4px !important; font-size: 13px !important; }
[data-testid="stChatMessage"] pre { border-radius: 10px !important; padding: 14px !important; }

/* Sidebar labels */
[data-testid="stSidebar"] label { font-size: 11px !important; text-transform: uppercase !important; letter-spacing: 0.5px !important; }

/* Sidebar button full-width */
[data-testid="stSidebar"] .stButton > button { width: 100% !important; border-radius: 8px !important; font-size: 13px !important; }

/* Images in chat */
[data-testid="stChatMessage"] img { border-radius: 10px !important; max-width: 360px !important; margin-top: 8px !important; }

/* Scrollbar */
::-webkit-scrollbar { width: 5px; }
::-webkit-scrollbar-thumb { border-radius: 3px; }
</style>
""", unsafe_allow_html=True)

# ─── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### ⚙️ Connection")
    api_url = st.text_input(
        "API URL",
        value="",
        placeholder="https://xxxx.ngrok-free.app",
        help="Base URL of your OpenAI-compatible server."
    )
    api_key = st.text_input(
        "API Key",
        value="EMPTY",
        type="password",
        help="Leave 'EMPTY' if no key is required."
    )
    model_name = st.text_input(
        "Model Name",
        value="qwen",
        help="Model ID sent in the request."
    )

    st.divider()
    st.markdown("### 🎛️ Generation")
    system_prompt = st.text_area(
        "System Prompt",
        value="You are a helpful, thoughtful assistant. Think step by step.",
        height=100
    )
    max_tokens = st.slider("Max Tokens", 64, 8192, 2048, step=64)
    temperature = st.slider("Temperature", 0.0, 2.0, 0.7, step=0.05)

    st.divider()
    if st.button("🗑️  Clear conversation"):
        st.session_state.messages = []
        st.rerun()

# ─── Session state ────────────────────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = []

# ─── Welcome screen ───────────────────────────────────────────────────────────
if not st.session_state.messages:
    st.markdown("""
    <div class="welcome-wrap">
      <div class="welcome-logo">🤖</div>
      <div class="welcome-title">How can I help you today?</div>
      <div class="welcome-sub">
        Configure your API in the sidebar, then start chatting.<br>
        Supports text and image (multimodal) inputs.
      </div>
    </div>
    """, unsafe_allow_html=True)

# ─── Render history ───────────────────────────────────────────────────────────
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        content = message["content"]
        if isinstance(content, list):
            for part in content:
                if part.get("type") == "text":
                    st.markdown(part["text"])
                elif part.get("type") == "image_url":
                    st.image(part["image_url"]["url"])
        else:
            st.markdown(content)

# ─── Stream generator ─────────────────────────────────────────────────────────
def stream_response(api_endpoint, headers, payload):
    try:
        resp = requests.post(api_endpoint, headers=headers, json=payload, stream=True, timeout=120)
        resp.raise_for_status()
        for line in resp.iter_lines():
            if line:
                decoded = line.decode("utf-8")
                if decoded.startswith("data: "):
                    data_str = decoded[6:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                        if chunk.get("choices"):
                            token = chunk["choices"][0].get("delta", {}).get("content", "")
                            if token:
                                yield token
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue
    except Exception as e:
        yield f"\n\n❌ **Error connecting to the API**: `{e}`\n\nEnsure the Server is running and the URL is correct."

# ─── Chat input ───────────────────────────────────────────────────────────────
if chat_input := st.chat_input(
    "Message ChatLLM...",
    accept_file=True,
    file_type=["png", "jpg", "jpeg", "webp"]
):
    prompt = chat_input.text
    uploaded_file = chat_input["files"][0] if chat_input["files"] else None

    if uploaded_file:
        b64 = base64.b64encode(uploaded_file.getvalue()).decode("utf-8")
        mime = uploaded_file.type
        user_content = [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}
        ]
    else:
        user_content = prompt

    with st.chat_message("user"):
        if isinstance(user_content, list):
            for part in user_content:
                if part.get("type") == "text":
                    st.markdown(part["text"])
                elif part.get("type") == "image_url":
                    st.image(part["image_url"]["url"])
        else:
            st.markdown(user_content)

    st.session_state.messages.append({"role": "user", "content": user_content})

    if not api_url.strip():
        with st.chat_message("assistant"):
            st.warning("⚠️ Please enter the API URL in the sidebar to continue.")
    else:
        base_url = api_url.strip().rstrip("/")
        if base_url.endswith("/chat/completions"):
            api_endpoint = base_url
        elif base_url.endswith("/v1"):
            api_endpoint = f"{base_url}/chat/completions"
        else:
            api_endpoint = f"{base_url}/v1/chat/completions"

        payload_messages = []
        if system_prompt.strip():
            payload_messages.append({"role": "system", "content": system_prompt})
        payload_messages.extend(st.session_state.messages)

        payload = {
            "model": model_name.strip() or "qwen",
            "messages": payload_messages,
            "stream": True,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key.strip()}",
        }

        with st.chat_message("assistant"):
            full_response = st.write_stream(stream_response(api_endpoint, headers, payload))

        st.session_state.messages.append({"role": "assistant", "content": full_response})
