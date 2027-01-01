# Gemini Chatbot (Python + `google-genai` + Streamlit + PostgreSQL)

A streaming multi-turn chatbot built with **Python 3.12**, the official **`google-genai`** SDK, **Streamlit**, and **PostgreSQL** (`st.connection`).

## Features

- **Streaming responses** rendered token-by-token using `st.write_stream`
- **Multi-turn & multi-chat memory** with **PostgreSQL** persistence (`db.py`) and automatic fallback to session memory when no database is configured
- **Workspace / User ID isolation** so multiple users or profiles keep separate saved chats and settings
- **Sidebar & Settings modal** with **New chat**, **Clear conversation**, **Recent chats**, and a bottom-pinned **Settings** popup displaying editable controls and a full configuration summary
- **Model switcher** (`gemini-3.8-flash`, `gemini-4-hydrogen`, `gemini-4-neon`, `gemini-4-carbon`, `gemini-3.1-flash-lite`, or any custom model ID)
- **Configurable system prompt & temperature**
- **API key support** via `.env` (`GEMINI_API_KEY`), `.streamlit/secrets.toml`, or directly in Settings

## Setup

1. **Create and activate the virtual environment** (already created if `.venv` exists):

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install dependencies**:

   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. **Configure your Gemini API key**:

   Get a key from [Google AI Studio](https://aistudio.google.com/apikey), then copy `.env.example` to `.env`:

   ```powershell
   Copy-Item .env.example .env
   ```

   Edit `.env` and replace `your_api_key_here` with your real key (or paste it into Settings at runtime).

4. **Configure PostgreSQL (optional for local testing, required for persistent multi-user storage)**:

   Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and enter your PostgreSQL credentials:

   ```powershell
   Copy-Item .streamlit\secrets.toml.example .streamlit\secrets.toml
   ```

   *(Alternatively, set `DATABASE_URL=postgresql://...` in `.env`.)*

5. **Run the chatbot**:

   ```powershell
   .\.venv\Scripts\python.exe -m streamlit run app.py
   ```
