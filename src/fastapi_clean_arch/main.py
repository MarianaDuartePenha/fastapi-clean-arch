"""Ponto de entrada ASGI: ``uvicorn fastapi_clean_arch.main:app``."""

from __future__ import annotations

from fastapi import FastAPI

from fastapi_clean_arch.composition import build_app

app: FastAPI = build_app()
