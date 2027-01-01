"""PostgreSQL persistence layer using Streamlit's st.connection('sql')."""

from __future__ import annotations

import os
from typing import Any

import streamlit as st

try:
    from sqlalchemy import text
except ImportError:  # pragma: no cover - handled gracefully at runtime
    text = None  # type: ignore[assignment]


SCHEMA_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS chatbot_settings (
        user_id TEXT PRIMARY KEY,
        selected_model TEXT NOT NULL,
        custom_model_id TEXT NOT NULL,
        system_instruction TEXT NOT NULL,
        temperature DOUBLE PRECISION NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS chat_sessions (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        title TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_chat_sessions_user_updated
        ON chat_sessions (user_id, updated_at DESC)
    """,
    """
    CREATE TABLE IF NOT EXISTS chat_messages (
        id BIGSERIAL PRIMARY KEY,
        session_id TEXT NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
        role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
        content TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_chat_messages_session_id
        ON chat_messages (session_id, id ASC)
    """,
)


def _has_secrets_connection() -> bool:
    """Return True if [connections.postgresql] is defined in Streamlit secrets."""
    try:
        connections = st.secrets.get("connections", {})
        return "postgresql" in connections
    except Exception:
        return False


def _config_source() -> tuple[str | None, str]:
    """Identify how PostgreSQL is configured without exposing credentials."""
    if _has_secrets_connection():
        return "secrets", ".streamlit/secrets.toml ([connections.postgresql])"
    if os.getenv("DATABASE_URL", "").strip():
        return "env", ".env (DATABASE_URL)"
    return None, "Not configured"


@st.cache_resource
def _ensure_schema_once(_conn: Any) -> bool:
    """Create database tables and indexes once per cached connection."""
    if text is None:
        raise RuntimeError("SQLAlchemy is required for PostgreSQL storage.")
    with _conn.session as session:
        for stmt in SCHEMA_STATEMENTS:
            session.execute(text(stmt))
        session.commit()
    return True


def get_connection() -> tuple[Any | None, str]:
    """Return an initialized SQLConnection and a human-readable status message."""
    if text is None:
        return (
            None,
            "SQLAlchemy / psycopg2-binary not installed (run pip install -r requirements.txt)",
        )

    source, label = _config_source()
    if source is None:
        return (
            None,
            "No PostgreSQL config in .streamlit/secrets.toml or DATABASE_URL (using session memory)",
        )

    try:
        if source == "secrets":
            conn = st.connection("postgresql", type="sql")
        else:
            conn = st.connection(
                "postgresql",
                type="sql",
                url=os.getenv("DATABASE_URL", "").strip(),
            )
        _ensure_schema_once(conn)
        return conn, f"Connected ({label})"
    except Exception as exc:
        return None, f"Connection error ({label}): {exc}"


def load_user_settings(conn: Any, user_id: str) -> dict[str, Any] | None:
    """Fetch saved settings for a workspace/user from PostgreSQL."""
    df = conn.query(
        """
        SELECT selected_model, custom_model_id, system_instruction, temperature
        FROM chatbot_settings
        WHERE user_id = :user_id
        """,
        params={"user_id": user_id},
        ttl=0,
        show_spinner=False,
    )
    if df.empty:
        return None
    row = df.iloc[0]
    return {
        "selected_model": str(row["selected_model"]),
        "custom_model_id": str(row["custom_model_id"]),
        "system_instruction": str(row["system_instruction"]),
        "temperature": float(row["temperature"]),
    }


def save_user_settings(
    conn: Any,
    user_id: str,
    selected_model: str,
    custom_model_id: str,
    system_instruction: str,
    temperature: float,
) -> None:
    """Insert or update workspace/user settings in PostgreSQL."""
    if text is None:
        return
    with conn.session as session:
        session.execute(
            text(
                """
                INSERT INTO chatbot_settings (
                    user_id, selected_model, custom_model_id, system_instruction, temperature, updated_at
                )
                VALUES (
                    :user_id, :selected_model, :custom_model_id, :system_instruction, :temperature, NOW()
                )
                ON CONFLICT (user_id) DO UPDATE SET
                    selected_model = EXCLUDED.selected_model,
                    custom_model_id = EXCLUDED.custom_model_id,
                    system_instruction = EXCLUDED.system_instruction,
                    temperature = EXCLUDED.temperature,
                    updated_at = NOW()
                """
            ),
            {
                "user_id": user_id,
                "selected_model": selected_model,
                "custom_model_id": custom_model_id,
                "system_instruction": system_instruction,
                "temperature": float(temperature),
            },
        )
        session.commit()


def list_chat_sessions(conn: Any, user_id: str, limit: int = 30) -> list[dict[str, str]]:
    """Return recent chat sessions for a user ordered newest first."""
    df = conn.query(
        """
        SELECT id, title
        FROM chat_sessions
        WHERE user_id = :user_id
        ORDER BY updated_at DESC
        LIMIT :limit
        """,
        params={"user_id": user_id, "limit": limit},
        ttl=0,
        show_spinner=False,
    )
    return [
        {"id": str(row["id"]), "title": str(row["title"])}
        for _, row in df.iterrows()
    ]


def load_chat_messages(conn: Any, session_id: str) -> list[dict[str, str]]:
    """Return ordered messages for a chat session."""
    df = conn.query(
        """
        SELECT role, content
        FROM chat_messages
        WHERE session_id = :session_id
        ORDER BY id ASC
        """,
        params={"session_id": session_id},
        ttl=0,
        show_spinner=False,
    )
    return [
        {"role": str(row["role"]), "content": str(row["content"])}
        for _, row in df.iterrows()
    ]


def save_chat_turn(
    conn: Any,
    session_id: str,
    user_id: str,
    title: str,
    user_prompt: str,
    assistant_reply: str,
) -> None:
    """Persist a completed user/assistant turn and ensure the session row exists."""
    if text is None:
        return
    with conn.session as session:
        session.execute(
            text(
                """
                INSERT INTO chat_sessions (id, user_id, title, created_at, updated_at)
                VALUES (:id, :user_id, :title, NOW(), NOW())
                ON CONFLICT (id) DO UPDATE SET
                    updated_at = NOW()
                """
            ),
            {"id": session_id, "user_id": user_id, "title": title},
        )
        session.execute(
            text(
                """
                INSERT INTO chat_messages (session_id, role, content)
                VALUES (:session_id, 'user', :user_prompt),
                       (:session_id, 'assistant', :assistant_reply)
                """
            ),
            {
                "session_id": session_id,
                "user_prompt": user_prompt,
                "assistant_reply": assistant_reply,
            },
        )
        session.commit()


def delete_chat_session(conn: Any, session_id: str, user_id: str) -> None:
    """Delete a chat session (and its messages via ON DELETE CASCADE)."""
    if text is None:
        return
    with conn.session as session:
        session.execute(
            text(
                """
                DELETE FROM chat_sessions
                WHERE id = :session_id AND user_id = :user_id
                """
            ),
            {"session_id": session_id, "user_id": user_id},
        )
        session.commit()
