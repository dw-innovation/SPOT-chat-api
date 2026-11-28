"""CAP-c17: "show me Paris" moves the map to the place and builds no search.

The wording is read by the code, not the model: a request to look at a named place is a move of the view, which the
frontend makes (it looks the place up like any area). Only a place written with a capital letter counts, so "show me
cafes" and "show me Berlin cafes in Mitte" stay searches.
"""

import re

_VERB = (r"(?:please\s+)?(?:show me|take me to|go to|zoom (?:in )?(?:on|to)|pan to|jump to|fly to|"
         r"(?:centre|center) (?:the map )?(?:on|at)|move the map to)")
_PLACE = r"(?:the map (?:of|at)\s+)?(?P<place>[A-ZÀ-Þ][\w'.À-ɏ-]*(?:[ ,]+[A-ZÀ-Þ]?[\w'.À-ɏ-]*){0,4})"
_FOCUS_RE = re.compile(rf"^\s*{_VERB}\s+{_PLACE}\s*[.!]?\s*$", re.IGNORECASE)
_NOT_PLACE = re.compile(r"\b(?:in|near|with|within|around|next|close|and|or|from|of the|where|that|which)\b", re.IGNORECASE)


def focus_place(message: str) -> str | None:
    """The place a message only asks to look at, or None."""
    message = re.sub(r"\s+on the map(?=\s*[.!]?\s*$)", "", message or "", flags=re.IGNORECASE)
    match = _FOCUS_RE.match(message)
    if not match:
        return None
    place = " ".join(match.group("place").replace(",", ", ").split()).replace(" ,", ",").strip(" ,.")
    # the capital letter is checked on the text as typed (the pattern ignores case for the verb)
    typed = message[match.start("place"):match.end("place")]
    if not typed[:1].isupper() or _NOT_PLACE.search(place) or not 2 <= len(place) <= 60:
        return None
    return place


def focus_hint(message: str) -> str:
    """A note of the user turn: the map moves by itself, no search is built."""
    place = focus_place(message)
    if not place:
        return ""
    return (f"\n\nThe user only asks to look at \"{place}\": the map moves there by itself. Build no query and change "
            "nothing; answer in one short sentence and say what they can search for there.")
