import os
import uuid

from dotenv import load_dotenv
from google import genai
from google.genai import types
import streamlit as st

import db

load_dotenv()

PRESET_MODELS = [
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
    "gemini-4-neon",
    "gemini-4-carbon",
    "gemini-3.1-flash-lite",
    "Custom...",
]

DEFAULT_USER_ID = "default"
DEFAULT_MODEL = PRESET_MODELS[0]
DEFAULT_SYSTEM_INSTRUCTION = "You are a helpful, clear, and concise AI assistant."
DEFAULT_TEMPERATURE = 1.0

st.set_page_config(
    page_title="Gemini Chatbot",
    page_icon=":material/chat:",
    layout="centered",
)


def get_default_api_key() -> str:
    """Read Gemini API key from environment or Streamlit secrets."""
    env_key = os.getenv("GEMINI_API_KEY", "").strip()
    if env_key:
        return env_key
    try:
        return str(st.secrets.get("GEMINI_API_KEY", "")).strip()
    except Exception:
        return ""


def init_session_state(conn: object | None) -> None:
    """Initialize persisted session state values once per user session."""
    if "user_id" not in st.session_state:
        query_user = st.query_params.get("user", DEFAULT_USER_ID)
        st.session_state.user_id = str(query_user).strip() or DEFAULT_USER_ID

    st.session_state.setdefault("active_chat_id", uuid.uuid4().hex)
    st.session_state.setdefault("chats", {})
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("api_key", get_default_api_key())
    st.session_state.setdefault("selected_model", DEFAULT_MODEL)
    st.session_state.setdefault("custom_model_id", DEFAULT_MODEL)
    st.session_state.setdefault("system_instruction", DEFAULT_SYSTEM_INSTRUCTION)
    st.session_state.setdefault("temperature", DEFAULT_TEMPERATURE)
    st.session_state.setdefault("loaded_settings_user", None)

    if conn is not None and st.session_state.loaded_settings_user != st.session_state.user_id:
        saved = db.load_user_settings(conn, st.session_state.user_id)
        if saved is not None:
            st.session_state.selected_model = (
                saved["selected_model"]
                if saved["selected_model"] in PRESET_MODELS
                else DEFAULT_MODEL
            )
            st.session_state.custom_model_id = saved["custom_model_id"]
            st.session_state.system_instruction = saved["system_instruction"]
            st.session_state.temperature = saved["temperature"]
        st.session_state.loaded_settings_user = st.session_state.user_id


def get_active_model_id() -> str:
    """Return the active Gemini model ID based on the current selection."""
    if st.session_state.selected_model == "Custom...":
        return st.session_state.custom_model_id.strip()
    return st.session_state.selected_model


def mask_api_key(key: str) -> str:
    """Return a masked representation of an API key without exposing the secret."""
    if not key:
        return "Not set"
    if len(key) <= 8:
        return f"{'*' * len(key)} ({len(key)} chars)"
    return f"{key[:4]}...{key[-4:]} ({len(key)} chars)"


def persist_current_settings(conn: object | None) -> None:
    """Save active non-secret settings to PostgreSQL when connected."""
    if conn is None:
        return
    try:
        db.save_user_settings(
            conn=conn,
            user_id=st.session_state.user_id,
            selected_model=st.session_state.selected_model,
            custom_model_id=st.session_state.custom_model_id,
            system_instruction=st.session_state.system_instruction,
            temperature=st.session_state.temperature,
        )
    except Exception as exc:
        st.warning(f"Could not save settings to PostgreSQL: {exc}")


def apply_user_switch(conn: object | None, new_user_id: str) -> None:
    """Switch the active workspace/user ID and reload its persisted settings."""
    cleaned = new_user_id.strip() or DEFAULT_USER_ID
    if cleaned == st.session_state.user_id:
        return
    st.session_state.user_id = cleaned
    st.session_state.active_chat_id = uuid.uuid4().hex
    st.session_state.messages = []
    st.session_state.loaded_settings_user = None
    if conn is not None:
        saved = db.load_user_settings(conn, cleaned)
        if saved is not None:
            st.session_state.selected_model = (
                saved["selected_model"]
                if saved["selected_model"] in PRESET_MODELS
                else DEFAULT_MODEL
            )
            st.session_state.custom_model_id = saved["custom_model_id"]
            st.session_state.system_instruction = saved["system_instruction"]
            st.session_state.temperature = saved["temperature"]
        else:
            st.session_state.selected_model = DEFAULT_MODEL
            st.session_state.custom_model_id = DEFAULT_MODEL
            st.session_state.system_instruction = DEFAULT_SYSTEM_INSTRUCTION
            st.session_state.temperature = DEFAULT_TEMPERATURE
        st.session_state.loaded_settings_user = cleaned
    st.session_state.dialog_user_id = cleaned
    st.session_state.dialog_selected_model = st.session_state.selected_model
    st.session_state.dialog_custom_model_id = st.session_state.custom_model_id
    st.session_state.dialog_system_instruction = st.session_state.system_instruction
    st.session_state.dialog_temperature = st.session_state.temperature


def build_history(messages: list[dict[str, str]]) -> list[types.Content]:
    """Convert session chat history into google-genai Content objects."""
    history: list[types.Content] = []
    for msg in messages:
        role = "model" if msg["role"] == "assistant" else "user"
        history.append(
            types.Content(
                role=role,
                parts=[types.Part.from_text(text=msg["content"])],
            )
        )
    return history


def stream_gemini_reply(
    api_key: str,
    model_id: str,
    prompt: str,
    prior_messages: list[dict[str, str]],
    system_instruction: str,
    temperature: float,
):
    """Stream text chunks from a Gemini multi-turn chat session."""
    client = genai.Client(api_key=api_key)
    config = types.GenerateContentConfig(
        system_instruction=system_instruction.strip() or None,
        temperature=temperature,
    )
    chat = client.chats.create(
        model=model_id,
        config=config,
        history=build_history(prior_messages),
    )
    for chunk in chat.send_message_stream(prompt):
        if chunk.text:
            yield chunk.text


def start_new_chat() -> None:
    """Open a fresh empty conversation."""
    if st.session_state.messages:
        st.session_state.active_chat_id = uuid.uuid4().hex
        st.session_state.messages = []


def open_saved_chat(conn: object | None, session_id: str) -> None:
    """Load an existing conversation from PostgreSQL or session memory."""
    st.session_state.active_chat_id = session_id
    if conn is not None:
        st.session_state.messages = db.load_chat_messages(conn, session_id)
    else:
        st.session_state.messages = list(
            st.session_state.chats.get(session_id, [])
        )


def clear_active_chat(conn: object | None) -> None:
    """Delete the active conversation from storage and clear messages."""
    session_id = st.session_state.active_chat_id
    if conn is not None:
        try:
            db.delete_chat_session(conn, session_id, st.session_state.user_id)
        except Exception as exc:
            st.warning(f"Could not delete conversation from PostgreSQL: {exc}")
    st.session_state.chats.pop(session_id, None)
    st.session_state.active_chat_id = uuid.uuid4().hex
    st.session_state.messages = []


def open_settings_dialog(conn: object | None, db_status: str, saved_chat_count: int) -> None:
    """Launch the Settings modal dialog with current connection context."""
    _render_settings_dialog(conn, db_status, saved_chat_count)


@st.dialog(
    "Settings",
    icon=":material/settings:",
    width="medium",
    on_dismiss="rerun",
)
def _render_settings_dialog(
    conn: object | None,
    db_status: str,
    saved_chat_count: int,
) -> None:
    """Render all editable settings and a full read-only summary in a modal popup."""
    if "dialog_user_id" not in st.session_state:
        st.session_state.dialog_user_id = st.session_state.user_id
    if "dialog_api_key" not in st.session_state:
        st.session_state.dialog_api_key = st.session_state.api_key
    if "dialog_selected_model" not in st.session_state:
        st.session_state.dialog_selected_model = (
            st.session_state.selected_model
            if st.session_state.selected_model in PRESET_MODELS
            else DEFAULT_MODEL
        )
    if "dialog_custom_model_id" not in st.session_state:
        st.session_state.dialog_custom_model_id = st.session_state.custom_model_id
    if "dialog_system_instruction" not in st.session_state:
        st.session_state.dialog_system_instruction = (
            st.session_state.system_instruction
        )
    if "dialog_temperature" not in st.session_state:
        st.session_state.dialog_temperature = st.session_state.temperature

    def sync_user_id() -> None:
        apply_user_switch(conn, st.session_state.dialog_user_id)

    def sync_api_key() -> None:
        st.session_state.api_key = st.session_state.dialog_api_key

    def sync_selected_model() -> None:
        st.session_state.selected_model = st.session_state.dialog_selected_model
        persist_current_settings(conn)

    def sync_custom_model() -> None:
        st.session_state.custom_model_id = (
            st.session_state.dialog_custom_model_id.strip()
        )
        persist_current_settings(conn)

    def sync_system_instruction() -> None:
        st.session_state.system_instruction = (
            st.session_state.dialog_system_instruction
        )
        persist_current_settings(conn)

    def sync_temperature() -> None:
        st.session_state.temperature = st.session_state.dialog_temperature
        persist_current_settings(conn)

    def reset_settings() -> None:
        default_key = get_default_api_key()
        st.session_state.api_key = default_key
        st.session_state.selected_model = DEFAULT_MODEL
        st.session_state.custom_model_id = DEFAULT_MODEL
        st.session_state.system_instruction = DEFAULT_SYSTEM_INSTRUCTION
        st.session_state.temperature = DEFAULT_TEMPERATURE
        st.session_state.dialog_api_key = default_key
        st.session_state.dialog_selected_model = DEFAULT_MODEL
        st.session_state.dialog_custom_model_id = DEFAULT_MODEL
        st.session_state.dialog_system_instruction = DEFAULT_SYSTEM_INSTRUCTION
        st.session_state.dialog_temperature = DEFAULT_TEMPERATURE
        persist_current_settings(conn)

    st.text_input(
        "Workspace / User ID",
        key="dialog_user_id",
        on_change=sync_user_id,
        help="Separates saved conversations and settings per user in PostgreSQL.",
    )

    st.text_input(
        "Gemini API key",
        type="password",
        key="dialog_api_key",
        on_change=sync_api_key,
        help="Get your key from Google AI Studio (aistudio.google.com/apikey).",
    )

    selected_model = st.selectbox(
        "Model",
        options=PRESET_MODELS,
        key="dialog_selected_model",
        on_change=sync_selected_model,
    )
    if selected_model == "Custom...":
        st.text_input(
            "Custom model ID",
            key="dialog_custom_model_id",
            on_change=sync_custom_model,
        )

    st.text_area(
        "System instruction",
        height=100,
        key="dialog_system_instruction",
        on_change=sync_system_instruction,
    )

    st.slider(
        "Temperature",
        min_value=0.0,
        max_value=2.0,
        step=0.1,
        key="dialog_temperature",
        on_change=sync_temperature,
    )

    st.subheader("All setting values")
    with st.container(border=True, gap="xsmall"):
        default_key = get_default_api_key()
        if not st.session_state.api_key:
            key_source = "Not configured"
        elif default_key and st.session_state.api_key == default_key:
            key_source = "Environment / secrets"
        else:
            key_source = "Manual input"

        active_model = get_active_model_id() or "Not set"
        storage_mode = "PostgreSQL (`st.connection`)" if conn is not None else "Session memory (fallback)"
        st.markdown(f"**Workspace / User ID:** `{st.session_state.user_id}`")
        st.markdown(f"**API key:** `{mask_api_key(st.session_state.api_key)}` ({key_source})")
        st.markdown(f"**Model preset:** `{st.session_state.selected_model}`")
        st.markdown(f"**Active model ID:** `{active_model}`")
        st.markdown(f"**Temperature:** `{st.session_state.temperature:.1f}` (range `0.0` – `2.0`)")
        st.markdown(f"**Storage:** {storage_mode}")
        st.caption(db_status)
        st.markdown(
            f"**Messages in active chat:** `{len(st.session_state.messages)}` · "
            f"**Saved chats:** `{saved_chat_count}`"
        )
        st.markdown("**System instruction:**")
        st.code(
            st.session_state.system_instruction.strip() or "(Empty — none set)",
            language=None,
        )

    with st.container(horizontal=True, horizontal_alignment="right"):
        st.button(
            "Reset defaults",
            icon=":material/restart_alt:",
            on_click=reset_settings,
            key="reset_settings_btn",
        )
        if st.button(
            "Done",
            type="primary",
            icon=":material/check:",
            key="close_settings_btn",
        ):
            target_user = st.session_state.dialog_user_id.strip() or DEFAULT_USER_ID
            if target_user != st.session_state.user_id:
                apply_user_switch(conn, target_user)
            else:
                st.session_state.api_key = st.session_state.dialog_api_key
                st.session_state.selected_model = st.session_state.dialog_selected_model
                if st.session_state.selected_model == "Custom...":
                    st.session_state.custom_model_id = (
                        st.session_state.dialog_custom_model_id.strip()
                    )
                st.session_state.system_instruction = (
                    st.session_state.dialog_system_instruction
                )
                st.session_state.temperature = st.session_state.dialog_temperature
                persist_current_settings(conn)
            st.rerun()


conn, db_status = db.get_connection()
init_session_state(conn)

api_key = st.session_state.api_key
model_id = get_active_model_id()
system_instruction = st.session_state.system_instruction
temperature = st.session_state.temperature

if conn is not None:
    try:
        recent_sessions = db.list_chat_sessions(conn, st.session_state.user_id)
    except Exception:
        recent_sessions = []
else:
    recent_sessions = [
        {"id": cid, "title": msgs[0]["content"][:48]}
        for cid, msgs in reversed(st.session_state.chats.items())
        if msgs
    ]

with st.sidebar:
    with st.container(key="sidebar_root"):
        st.subheader("Gemini Chatbot")
        storage_label = "PostgreSQL" if conn is not None else "Session memory"
        st.caption(f"Model: `{model_id or 'Not set'}` · {storage_label}")

        with st.container(gap="xsmall"):
            st.button(
                "New chat",
                icon=":material/edit_square:",
                width="stretch",
                key="new_chat_btn",
                on_click=start_new_chat,
            )
            st.button(
                "Clear conversation",
                icon=":material/delete_sweep:",
                width="stretch",
                key="clear_conversation_btn",
                on_click=clear_active_chat,
                args=(conn,),
            )

        if recent_sessions:
            st.space("xsmall")
            st.caption("Recent chats")
            with st.container(gap=None):
                for sess in recent_sessions:
                    sid = sess["id"]
                    title = sess["title"]
                    label = (
                        f"**{title}**"
                        if sid == st.session_state.active_chat_id
                        else title
                    )
                    st.button(
                        label,
                        type="tertiary",
                        wrap=False,
                        key=f"chat_{sid}",
                        on_click=open_saved_chat,
                        args=(conn, sid),
                    )

        with st.container(key="sidebar_bottom"):
            st.divider()
            st.button(
                "Settings",
                icon=":material/settings:",
                width="stretch",
                key="open_settings_btn",
                on_click=open_settings_dialog,
                args=(conn, db_status, len(recent_sessions)),
            )

    st.html(
        """
        <style>
        .st-key-sidebar_root {
            min-height: calc(100dvh - 6.5rem);
            display: flex;
            flex-direction: column;
        }
        .st-key-sidebar_bottom {
            margin-top: auto;
        }
        </style>
        """
    )

st.title("Gemini Chatbot")
st.caption(
    f"Powered by Python 3.12 · `google-genai` · Streamlit · Model: `{model_id or 'Not set'}`"
)

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("Ask Gemini anything..."):
    if not api_key:
        st.warning(
            "Please enter your Gemini API key in Settings (bottom of the left sidebar) or set `GEMINI_API_KEY` in a `.env` file."
        )
        st.stop()

    if not model_id:
        st.warning(
            "Please specify a valid Gemini model ID in Settings (bottom of the left sidebar)."
        )
        st.stop()

    prior_messages = list(st.session_state.messages)
    st.session_state.messages.append({"role": "user", "content": prompt})

    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        try:
            response_text = str(
                st.write_stream(
                    stream_gemini_reply(
                        api_key=api_key,
                        model_id=model_id,
                        prompt=prompt,
                        prior_messages=prior_messages,
                        system_instruction=system_instruction,
                        temperature=temperature,
                    )
                )
            )
            st.session_state.messages.append(
                {"role": "assistant", "content": response_text}
            )
            active_id = st.session_state.active_chat_id
            st.session_state.chats[active_id] = list(st.session_state.messages)
            if conn is not None:
                try:
                    chat_title = st.session_state.messages[0]["content"][:60]
                    db.save_chat_turn(
                        conn=conn,
                        session_id=active_id,
                        user_id=st.session_state.user_id,
                        title=chat_title,
                        user_prompt=prompt,
                        assistant_reply=response_text,
                    )
                except Exception as db_exc:
                    st.warning(f"Reply shown, but failed to save to PostgreSQL: {db_exc}")
        except Exception as exc:
            st.session_state.messages.pop()
            st.error(f"Gemini API error: {exc}")
