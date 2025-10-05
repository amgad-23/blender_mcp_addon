# context_manager.py
"""
Simple client context memory for Blender MCP sessions.
Stores small pieces of per-client state (last render, assets, etc.).
"""

import threading
import json
from pathlib import Path

_lock = threading.Lock()
_contexts = {}
_context_file = Path("client_context.json")


def _save():
    """Persist contexts to disk."""
    try:
        with _lock:
            with open(_context_file, "w", encoding="utf-8") as f:
                json.dump(_contexts, f, indent=2)
    except Exception as e:
        print(f"[ContextManager] Warning: Could not save context: {e}")


def _load():
    """Load saved contexts from disk if available."""
    global _contexts
    if _context_file.exists():
        try:
            with open(_context_file, "r", encoding="utf-8") as f:
                _contexts = json.load(f)
        except Exception:
            _contexts = {}


def update_context(client_id: str, key: str, value):
    """Update a specific key for a given client."""
    with _lock:
        if client_id not in _contexts:
            _contexts[client_id] = {}
        _contexts[client_id][key] = value
        _save()


def get_context(client_id: str, key: str, default=None):
    """Retrieve a specific context key for a client."""
    with _lock:
        return _contexts.get(client_id, {}).get(key, default)


def clear_context(client_id: str):
    """Clear all stored context for a client."""
    with _lock:
        if client_id in _contexts:
            del _contexts[client_id]
            _save()


# Initialize on module import
_load()
