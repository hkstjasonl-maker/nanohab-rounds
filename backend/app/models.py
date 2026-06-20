"""Request/response shapes for the API."""
from __future__ import annotations

from typing import Any
from pydantic import BaseModel


class StartSessionRequest(BaseModel):
    case_code: str = "HK-D12-01"


class TurnRequest(BaseModel):
    text: str


class SpeechRequest(BaseModel):
    text: str


class PersonaInfo(BaseModel):
    display_name: str
    role: str
    demographics: str | None = None
    languages: str | None = None
    persona_title: str | None = None


class SessionState(BaseModel):
    session_id: str
    persona: PersonaInfo
    opening_line: str
    allowed_layer: int
    turn_cap: int
    turn_index: int
    retry_focus: str | None = None
    retry_of: str | None = None
    case_code: str
    case_title: str


class TurnResponse(BaseModel):
    persona_reply: str
    allowed_layer: int
    turn_index: int
    end_encounter: bool
    ended_on: str | None
    director: dict[str, Any]


class DebriefResponse(BaseModel):
    ended_on: str | None
    evaluation: dict[str, Any]
    coach: dict[str, Any]
    retry_focus: str
