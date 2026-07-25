"""
Conversation Memory Module
--------------------------
Provides session-based in-memory conversation history with TTL expiry.
This enables the agent to maintain context across multiple interactions
in the same session, improving coherence and reducing repetition.
"""
from __future__ import annotations
import asyncio
from datetime import datetime, timedelta
from typing import Optional
from collections import defaultdict

from models.schemas import HistoryEntry, SessionHistory
from config import settings


class ConversationMemory:
    """
    Thread-safe, TTL-expiring in-memory conversation store.
    
    Design choice: In-memory over persistent DB to keep the system
    dependency-free and deployable anywhere. For production, swap the
    backend to Redis or a vector store (e.g. Chroma) for semantic recall.
    """

    def __init__(self, ttl_minutes: int = 60):
        self._store: dict[str, list[HistoryEntry]] = defaultdict(list)
        self._timestamps: dict[str, datetime] = {}
        self._ttl = timedelta(minutes=ttl_minutes)
        self._lock = asyncio.Lock()

    async def add_entry(
        self,
        session_id: str,
        request: str,
        summary: str,
        document_id: str,
    ) -> None:
        async with self._lock:
            self._cleanup_expired()
            entry = HistoryEntry(
                session_id=session_id,
                timestamp=datetime.utcnow().isoformat(),
                request=request,
                summary=summary,
                document_id=document_id,
            )
            self._store[session_id].append(entry)
            self._timestamps[session_id] = datetime.utcnow()

    async def get_history(self, session_id: str) -> SessionHistory:
        async with self._lock:
            self._cleanup_expired()
            entries = self._store.get(session_id, [])
            return SessionHistory(
                session_id=session_id,
                entries=entries,
                total_interactions=len(entries),
            )

    async def get_context_summary(self, session_id: str) -> str:
        """
        Returns a short context string for the LLM prompt so the agent
        is aware of prior interactions in this session.
        """
        async with self._lock:
            entries = self._store.get(session_id, [])
            if not entries:
                return ""
            lines = ["Prior interactions in this session:"]
            for e in entries[-3:]:  # last 3 only to avoid token bloat
                lines.append(f"  - [{e.timestamp[:10]}] {e.request[:80]}... → {e.summary[:60]}")
            return "\n".join(lines)

    async def clear_session(self, session_id: str) -> None:
        async with self._lock:
            self._store.pop(session_id, None)
            self._timestamps.pop(session_id, None)

    def _cleanup_expired(self) -> None:
        now = datetime.utcnow()
        expired = [
            sid for sid, ts in self._timestamps.items()
            if now - ts > self._ttl
        ]
        for sid in expired:
            del self._store[sid]
            del self._timestamps[sid]

    @property
    def active_sessions(self) -> int:
        return len(self._store)


# Singleton instance
memory = ConversationMemory(ttl_minutes=settings.session_ttl_minutes)
