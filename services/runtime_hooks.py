from __future__ import annotations

"""Lightweight in-process function registry.

Some read-only logic (e.g. folder/disk scans) is defined as closures inside
route-registration functions such as ``routes/system_routes.py``'s
``register_system_routes``. Other subsystems (like the AI tool registry) need
to reuse that exact logic without duplicating it and without making a
self-referential HTTP call back into the same running server (which would be
slow and could exhaust the request thread pool). Route modules register a
callable here once at startup; callers simply look it up and invoke it
in-process.
"""

from typing import Any, Callable

_registry: dict[str, Callable[..., Any]] = {}


def register(name: str, fn: Callable[..., Any]) -> None:
    _registry[name] = fn


def get(name: str) -> Callable[..., Any] | None:
    return _registry.get(name)
