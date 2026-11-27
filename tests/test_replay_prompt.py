"""Replay findings the prompt answers: brand spelling and the object type next to a brand, and
a relation attached to the object the words belong to."""

from __future__ import annotations

from spot_chat.prompts import get_system_prompt


def _prompt() -> str:
    return " ".join(get_system_prompt().split())


def test_an_obvious_slip_in_a_chain_name_is_fixed_and_the_object_type_kept():
    prompt = _prompt()
    assert '"Starbuks" -> "brand:Starbucks"' in prompt
    assert 'never "brand:Aral petrol station" and never "brand:Aral" alone' in prompt
