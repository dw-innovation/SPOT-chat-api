"""CAP-c17: "show me Paris" moves the map to the place and builds no search.

The wording is read by the code, not the model: a request to look at a named place is a move of the view, which the
frontend makes (it looks the place up like any area). Only a place written with a capital letter counts, so "show me
cafes" and "show me Berlin cafes in Mitte" stay searches.

DF1: a message that is only a location is a move of the view too: coordinates alone or after "show me (where)",
"where is", "what is at" ("Show me where 50.935173, 6.953101 is at"), and "show me where <a place or an address> is".
Such a turn gets no tools, so nothing can be built for it (a 10 m circle with an invented "place" was searched).
"""

import re

_VERB = (r"(?:please\s+)?(?:show me|take me to|go to|zoom (?:in )?(?:on|to)|pan to|jump to|fly to|"
         r"(?:centre|center) (?:the map )?(?:on|at)|move the map to)")
_PLACE = r"(?:the map (?:of|at)\s+)?(?P<place>[A-ZÀ-Þ][\w'.À-ɏ-]*(?:[ ,]+[A-ZÀ-Þ]?[\w'.À-ɏ-]*){0,4})"
_FOCUS_RE = re.compile(rf"^\s*{_VERB}\s+{_PLACE}\s*[.!]?\s*$", re.IGNORECASE)
_NOT_PLACE = re.compile(r"\b(?:in|near|with|within|around|next|close|and|or|from|of the|where|that|which)\b", re.IGNORECASE)

# A latitude and a longitude in decimal degrees: "50.935173, 6.953101", "50.93 6.95", "-33.86;151.21".
_NUMBER = r"[-+]?\d{1,3}(?:\.\d+)?"
_COORDS = rf"(?P<lat>{_NUMBER})\s*[,; ]\s*(?P<lon>{_NUMBER})"
_ASK = (r"(?:please\s+)?(?:(?:can you\s+|could you\s+)?show me|tell me|where is|where's|what is at|what's at|"
        r"what is there at|go to|take me to|zoom (?:in )?(?:on|to)|pan to|jump to|fly to|(?:centre|center) "
        r"(?:the map )?(?:on|at)|find|locate)")
_WHERE = r"(?:\s+(?:where|what)(?:'s|\s+is)?)?"
_TAIL = r"(?:\s+(?:is|lies|are))?(?:\s+(?:at|located|on the map))?(?:\s+on the map)?\s*[.!?]?\s*$"
_COORDS_RE = re.compile(rf"^\s*(?:{_ASK}{_WHERE}\s+(?:the (?:point|location|place|coordinates?)\s+)?"
                        rf"(?:at\s+)?)?\(?{_COORDS}\)?{_TAIL}", re.IGNORECASE)
# "show me where Hauptstraße 5, Bonn is", "where is the Kölner Dom": the place between "where" and "is".
_WHERE_IS_RE = re.compile(r"^\s*(?:please\s+)?(?:(?:can you\s+|could you\s+)?show me where|where is|where's)\s+"
                          r"(?P<place>.{2,80}?)(?:\s+(?:is|lies)(?:\s+(?:at|located))?)?(?:\s+on the map)?\s*[.!?]?\s*$",
                          re.IGNORECASE)
# a place named with a capital letter (also after "the"), or an address (a street with a house number)
_NAMED = re.compile(r"^(?:the\s+)?[A-ZÀ-Þ0-9]|\d+\s*[a-z]?\s*,|\b\d{4,5}\b")
# words that make it a search, not a place: an object to find, a relation, a question about objects
_SEARCHY = re.compile(r"\b(?:near|nearby|within|around|next to|close to|with|any|all|some|every|nearest|closest|"
                      r"the best|good|can I|I can|to (?:eat|buy|drink|park|sleep|stay))\b", re.IGNORECASE)


def _coordinates(message: str) -> str | None:
    match = _COORDS_RE.match(message or "")
    if not match:
        return None
    lat, lon = float(match.group("lat")), float(match.group("lon"))
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (abs(lat) < 1e-9 and abs(lon) < 1e-9):
        return None
    if "." not in match.group("lat") + match.group("lon"):      # "show me 3 4" is no position
        return None
    return f"{match.group('lat').lstrip('+')}, {match.group('lon').lstrip('+')}"


def focus_place(message: str) -> str | None:
    """The place a message only asks to look at, or None."""
    coordinates = _coordinates(message)
    if coordinates:
        return coordinates
    message = re.sub(r"\s+on the map(?=\s*[.!]?\s*$)", "", message or "", flags=re.IGNORECASE)
    where = _WHERE_IS_RE.match(message)
    if where:
        place = " ".join(where.group("place").split()).strip(" ,.")
        if _NAMED.search(place) and not _SEARCHY.search(place) and 2 <= len(place) <= 80:
            return re.sub(r"^the\s+", "", place, flags=re.IGNORECASE) if place[:4].lower() == "the " and \
                place[4:5].isupper() else place
        return None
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
    return (f"\n\nThe user only asks to look at \"{place}\": the map moves there by itself and marks it. Build no "
            "query and change nothing (you have no tools in this turn); answer in one short sentence that the map "
            "shows it, and say what they can search for there.")


def focus_reply(place: str) -> str:
    """The reply when the model wrote none for such a message."""
    return (f"The map now shows {place}. Tell me what to look for there, for example \"cafes within 300 m\".")
