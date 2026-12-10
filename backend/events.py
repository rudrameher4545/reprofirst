import threading
import time
from typing import Any, Callable


class EventBus:
    """Thread-safe pub/sub event bus consumed by both CLI and FastAPI SSE streams."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.history: list[dict[str, Any]] = []
        self.listeners: list[Callable[[dict[str, Any]], None]] = []

    def emit(self, type_: str, **data: Any) -> dict[str, Any]:
        ev: dict[str, Any] = {"type": type_, "ts": time.time(), **data}
        with self._lock:
            self.history.append(ev)
            listeners_snapshot = list(self.listeners)
        for fn in listeners_snapshot:
            fn(ev)
        return ev

    def subscribe(self, listener: Callable[[dict[str, Any]], None]) -> list[dict[str, Any]]:
        """Attach a listener atomically and return a snapshot of prior events."""
        with self._lock:
            snapshot = list(self.history)
            self.listeners.append(listener)
        return snapshot

    def unsubscribe(self, listener: Callable[[dict[str, Any]], None]) -> None:
        with self._lock:
            if listener in self.listeners:
                self.listeners.remove(listener)
