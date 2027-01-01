# `python-chatbot` — Project Documentation

## 1. Project Overview

`python-chatbot` is a **streaming multi-turn AI chatbot** built with **Python 3.12** (`3.12.10` in the local `.venv`), **Streamlit**, the official **`google-genai`** SDK, and **PostgreSQL** via `st.connection("postgresql", type="sql")`.

It provides a browser-based chat interface where users can converse with Google Gemini models, switch models on the fly, customize system instructions and temperature, manage multiple conversations, and persist chats and settings per `Workspace / User ID` in PostgreSQL (with an automatic in-memory fallback when PostgreSQL is not configured).

---

## 2. Project Structure

```text
c:\2027\python-chatbot\
├── .git/                           # Local Git version-control metadata (hidden)
├── .streamlit/
│   ├── secrets.toml.example        # Template for [connections.postgresql] credentials
│   └── secrets.toml                # Local Streamlit secrets file (created by user, gitignored)
├── .venv/                          # Local Python 3.12.10 virtual environment (gitignored)
├── __pycache__/                    # Compiled Python bytecode cache (gitignored)
├── .env                            # Local environment secrets (GEMINI_API_KEY / optional DATABASE_URL, gitignored)
├── .env.example                    # Template environment file showing supported variables
├── .gitignore                      # Git ignore rules for secrets, caches, and .venv
├── app.py                          # Main Streamlit UI, Settings dialog, and Gemini streaming logic
├── db.py                           # PostgreSQL schema and CRUD persistence via st.connection
├── PROJECT_DOCUMENTATION.md        # Full project documentation
├── README.md                       # Quick-start overview, feature list, and setup instructions
└── requirements.txt                # Python package dependencies
```

---

## 3. Purpose and Detailed Breakdown of Every File

### `app.py`
The main Streamlit entry point and UI layer. It handles configuration, sidebar layout, the Settings popup dialog, session state, and streaming communication with the Gemini API.

Key components inside `app.py`:
- **Environment & Page Setup**
  - Calls `load_dotenv()` so variables from `.env` are loaded into `os.environ`.
  - Defines `PRESET_MODELS`: `gemini-3.8-flash` (default), `gemini-4-hydrogen`, `gemini-4-neon`, `gemini-4-carbon`, `gemini-3.1-flash-lite`, and `Custom...`.
  - Configures Streamlit via `st.set_page_config(page_title="Gemini Chatbot", page_icon=":material/chat:", layout="centered")`.
- **State, Settings & Helpers**
  - `get_default_api_key()`: Reads `GEMINI_API_KEY` from `os.environ` or `st.secrets`.
  - `init_session_state(conn)`: Initializes `user_id` (from `?user=...` query param or `"default"`), `active_chat_id`, `chats`, `messages`, and settings; loads saved settings for `user_id` from PostgreSQL when connected.
  - `get_active_model_id()` & `mask_api_key(key)`: Resolves the active model ID and formats a masked key preview.
  - `persist_current_settings(conn)` & `apply_user_switch(conn, new_user_id)`: Saves non-secret settings to PostgreSQL and reloads settings when switching `Workspace / User ID`.
  - `_render_settings_dialog(conn, db_status, saved_chat_count)`: `@st.dialog("Settings", ...)` popup showing editable inputs (`Workspace / User ID`, `Gemini API key`, `Model`, conditional `Custom model ID`, `System instruction`, `Temperature`), an **All setting values** summary panel (including storage status and active/saved chat counts), and **Reset defaults** / **Done** actions.
  - `build_history(messages)` & `stream_gemini_reply(...)`: Converts chat messages to `google.genai.types.Content` objects and streams tokens from `client.chats.create(...).send_message_stream(prompt)`.
- **Sidebar (`with st.sidebar:`)**
  - Top area (`sidebar_root`): Displays **Gemini Chatbot**, active model + storage mode caption, **New chat**, **Clear conversation**, and **Recent chats** loaded from PostgreSQL (or session fallback).
  - Bottom area (`sidebar_bottom`): Pinned to the bottom of the sidebar with a **Settings** button that opens the Settings popup.
- **Main Chat Interface**
  - Displays `st.title("Gemini Chatbot")`, active model caption, message history, and `st.chat_input("Ask Gemini anything...")`.
  - Streams replies with `st.write_stream`, updates `st.session_state`, and persists completed turns to PostgreSQL via `db.save_chat_turn`.

---

### `db.py`
The PostgreSQL persistence module built on Streamlit's `st.connection("postgresql", type="sql")` and SQLAlchemy:
- **Schema (`SCHEMA_STATEMENTS`, `_ensure_schema_once`)**: Automatically creates three tables and indexes on first connection:
  - `chatbot_settings`: Per-`user_id` model preset, custom model ID, system instruction, temperature, and `updated_at`.
  - `chat_sessions`: Per-user conversation threads (`id`, `user_id`, `title`, `created_at`, `updated_at`).
  - `chat_messages`: Ordered messages (`id`, `session_id` referencing `chat_sessions(id) ON DELETE CASCADE`, `role`, `content`, `created_at`).
- **Connection Handling (`get_connection`)**:
  - Reads `[connections.postgresql]` from `.streamlit/secrets.toml` if present, or falls back to `DATABASE_URL` in `.env`.
  - Returns `(None, status_message)` gracefully if SQLAlchemy/psycopg2 aren't installed yet or no DB config is provided, allowing the app to run in session-memory fallback mode.
- **CRUD Operations**:
  - `load_user_settings`, `save_user_settings`
  - `list_chat_sessions`, `load_chat_messages`, `save_chat_turn`, `delete_chat_session`

---

### `requirements.txt`
Python dependencies:
- `google-genai>=1.0.0` — Official Google GenAI SDK
- `streamlit>=1.40.0` — Web UI framework
- `python-dotenv>=1.0.0` — `.env` loader
- `SQLAlchemy>=2.0.0` — Required by `st.connection(..., type="sql")`
- `psycopg2-binary>=2.9.9` — PostgreSQL database driver

---

### `.streamlit/secrets.toml.example`
Template showing how to configure `[connections.postgresql]` (`dialect`, `host`, `port`, `database`, `username`, `password`, or `url`). Copy to `.streamlit/secrets.toml` (which is gitignored).

---

### `.env.example` & `.env`
- `.env.example`: Template documenting `GEMINI_API_KEY` and optional `DATABASE_URL`.
- `.env`: Local gitignored file storing your active `GEMINI_API_KEY` (and optional `DATABASE_URL`).

---

### `.gitignore`
Excludes `.venv/`, `.env`, `__pycache__/`, `*.py[cod]`, and `.streamlit/secrets.toml` from Git.

---

### `README.md`
Quick-start setup and run instructions for Windows PowerShell, including `.streamlit/secrets.toml` PostgreSQL setup.

---

## 4. How to Run Locally (Windows PowerShell)

```powershell
# 1. Install/update dependencies (adds SQLAlchemy & psycopg2-binary)
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Configure Gemini API key in .env
Copy-Item .env.example .env

# 3. Configure PostgreSQL in .streamlit/secrets.toml (or set DATABASE_URL in .env)
Copy-Item .streamlit\secrets.toml.example .streamlit\secrets.toml

# 4. Launch the Streamlit app
.\.venv\Scripts\python.exe -m streamlit run app.py
```
