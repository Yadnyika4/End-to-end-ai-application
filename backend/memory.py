"""
memory.py
---------
Per-session conversation memory and document storage.

Each `session_id` (supplied by the frontend, e.g. a Streamlit session) gets
its own LangChain `ConversationBufferWindowMemory` instance so multiple users
/ browser tabs can chat independently against the same backend process.

This is an in-memory store suitable for a demo / single-process deployment.
For production multi-worker deployments, back this with Redis or a database.
"""

import threading
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from langchain.memory import ConversationBufferWindowMemory

from config import settings
from models import ChatMessage, Role


@dataclass
class SessionData:
    """All state associated with a single conversation session."""

    memory: ConversationBufferWindowMemory
    document_text: Optional[str] = None
    document_name: Optional[str] = None
    history: List[ChatMessage] = field(default_factory=list)


class MemoryStore:
    """Thread-safe registry of per-session conversation memory."""

    def __init__(self, k: int = settings.max_memory_turns) -> None:
        self._sessions: Dict[str, SessionData] = {}
        self._k = k
        self._lock = threading.Lock()

    def get_or_create(self, session_id: str) -> SessionData:
        """Return the SessionData for a session, creating it if necessary."""
        with self._lock:
            if session_id not in self._sessions:
                memory = ConversationBufferWindowMemory(k=self._k, return_messages=False)
                self._sessions[session_id] = SessionData(memory=memory)
            return self._sessions[session_id]

    def add_turn(self, session_id: str, user_message: str, ai_message: str) -> None:
        """Record a user/assistant exchange in both LangChain memory and history log."""
        session = self.get_or_create(session_id)
        session.memory.save_context({"input": user_message}, {"output": ai_message})
        session.history.append(ChatMessage(role=Role.USER, content=user_message))
        session.history.append(ChatMessage(role=Role.ASSISTANT, content=ai_message))

    def get_history(self, session_id: str) -> List[ChatMessage]:
        """Return the full chat history for a session."""
        return self.get_or_create(session_id).history

    def get_memory_buffer(self, session_id: str) -> str:
        """Return the formatted conversation buffer LangChain uses as context."""
        session = self.get_or_create(session_id)
        return session.memory.load_memory_variables({}).get("history", "")

    def set_document(self, session_id: str, text: str, name: str) -> None:
        """Attach extracted PDF text to a session for later Q&A/summarization."""
        session = self.get_or_create(session_id)
        session.document_text = text
        session.document_name = name

    def get_document(self, session_id: str) -> Optional[str]:
        return self.get_or_create(session_id).document_text

    def clear(self, session_id: str) -> None:
        """Reset a session's conversation memory and history (keeps uploaded document)."""
        session = self.get_or_create(session_id)
        session.memory.clear()
        session.history.clear()


memory_store = MemoryStore()
