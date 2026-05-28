"""
Progress emitter for pipeline stages.

The orchestrator and individual stages emit semantic progress events
through a :class:`ProgressEmitter`. The CLI uses the default
:class:`NoOpEmitter` so existing behaviour is unchanged; the FastAPI
runner injects an emitter that writes WebSocket frames and persists
the event log to SQLite.

Event types and payload shapes are defined in
``docs/UI_API_CONTRACT.md`` §2.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ProgressEmitter(Protocol):
    """Minimal interface implemented by any progress sink."""

    def emit(self, event_type: str, payload: dict[str, Any]) -> None:
        ...


class NoOpEmitter:
    """Default emitter used by the CLI. Discards all events."""

    def emit(self, event_type: str, payload: dict[str, Any]) -> None:
        return None
