import os
from dotenv import load_dotenv
from google import genai
from google.genai import types
import streamlit as st

load_dotenv()

PRESET_MODELS = [
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
    "gemini-4-neon",
    "gemini-4-carbon",
    "gemini-3.1-flash-lite",
    "Custom...",
]

st.set_page_config(
    page_title="Gemini Chatbot",
    page_icon="💬",
    layout="centered",
)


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


with st.sidebar:
    st.header("Settings")

    env_key = os.getenv("GEMINI_API_KEY", "")
    api_key = st.text_input(
        "Gemini API Key",
        value=env_key,
        type="password",
        help="Get your key from Google AI Studio (aistudio.google.com/apikey).",
    )

    selected_model = st.selectbox("Model", options=PRESET_MODELS, index=0)
    if selected_model == "Custom...":
        model_id = st.text_input("Custom Model ID", value="gemini-3.8-flash").strip()
    else:
        model_id = selected_model

    system_instruction = st.text_area(
        "System Instruction",
        value="You are a helpful, clear, and concise AI assistant.",
        height=100,
    )

    temperature = st.slider(
        "Temperature",
        min_value=0.0,
        max_value=2.0,
        value=1.0,
        step=0.1,
    )

    if st.button("Clear Conversation", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

st.title("Gemini Chatbot")
st.caption(f"Powered by Python 3.12 · `google-genai` · Streamlit · Model: `{model_id}`")

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("Ask Gemini anything..."):
    if not api_key:
        st.warning(
            "Please enter your Gemini API key in the sidebar or set `GEMINI_API_KEY` in a `.env` file."
        )
        st.stop()

    if not model_id:
        st.warning("Please specify a valid Gemini model ID in the sidebar.")
        st.stop()

    prior_messages = list(st.session_state.messages)
    st.session_state.messages.append({"role": "user", "content": prompt})

    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        try:
            response_text = st.write_stream(
                stream_gemini_reply(
                    api_key=api_key,
                    model_id=model_id,
                    prompt=prompt,
                    prior_messages=prior_messages,
                    system_instruction=system_instruction,
                    temperature=temperature,
                )
            )
            st.session_state.messages.append(
                {"role": "assistant", "content": str(response_text)}
            )
        except Exception as exc:
            st.session_state.messages.pop()
            st.error(f"Gemini API error: {exc}")
