"""Compatibility entrypoint for ``uvicorn main:app`` and existing tests."""

from app.api.application import app

__all__ = ["app"]
