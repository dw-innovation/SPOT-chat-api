"""Handover points 17 to 21 of docs/ROADMAP.md (RM hand.17-21)."""

from __future__ import annotations

from spot_chat.policy import REFUSAL_CATEGORIES
from spot_chat.prompts import get_system_prompt


def _prompt() -> str:
    return " ".join(get_system_prompt().split())


def test_hand17_an_insult_in_the_reply_is_no_hate():
    assert "is not hate: it is off_topic at most, which does not close the chat" in REFUSAL_CATEGORIES["hate"].when
    assert "is not hate: it is off_topic at most" in _prompt()
