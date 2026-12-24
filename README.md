# Gemini Chatbot (Python + `google-genai` + Streamlit)

A streaming multi-turn chatbot built with **Python 3.12**, the official **`google-genai`** SDK, and **Streamlit**.

## Features

- **Streaming responses** rendered token-by-token using `st.write_stream`
- **Multi-turn memory** preserved across turns and settings changes
- **Model switcher** in the sidebar (`gemini-3.8-flash`, `gemini-4-hydrogen`, `gemini-4-neon`, `gemini-4-carbon`, `gemini-3.1-flash-lite`, or any custom model ID)
- **Configurable system prompt & temperature**
- **API key support** via `.env` (`GEMINI_API_KEY`) or directly in the sidebar

## Setup

1. **Create and activate the virtual environment** (already created if `.venv` exists):

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install dependencies**:

   ```powershell
   pip install -r requirements.txt
   ```

3. **Configure your Gemini API key**:

   Get a key from [Google AI Studio](https://aistudio.google.com/apikey), then copy `.env.example` to `.env`:

   ```powershell
   Copy-Item .env.example .env
   ```

   Edit `.env` and replace `your_api_key_here` with your real key (or paste it into the sidebar at runtime).

4. **Run the chatbot**:

   ```powershell
   .\.venv\Scripts\streamlit.exe run app.py
   ```
