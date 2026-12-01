"""Does a new search keep what the user asked for?

When the model builds a new search, some parts of the message can get lost on the way: a
distance or a height, an object that another object "has", a second bound of a range. Others
appear that the user never wrote: a cuisine or an object read into a vague word such as
"place" or "spot". `missing_parts` compares the message with the query the turn built and
lists such parts as short notes. The chat loop shows them to the model once, which then fixes
the query or leaves it as it is; nothing is changed here.

The checks are deliberately narrow (English wording, SPOT's descriptor table): a note that is
wrong costs one more model call, a part that is lost costs the user the search.
"""

from __future__ import annotations

import os
import re
import unicodedata

from .descriptors import get_descriptors, norm
from .policy import limitation
from .query import area_names
from .schema import MAX_ENTITIES, distances_in, in_metres, looks_like_distance, normalize_number

def extra_checks() -> bool:
    """RL6 (session 6 of the reliability plan): the checks and notes that did not meet the keep rule in their A/B
    stay behind SPOT_EXTRA_CHECKS, off by default: a name in quotes, a number of one object, a house number and an
    object related to nothing (coverage), a range's lower bound in min_value, a distance range or minimum distance on
    its own or in German and French (the finer terms), a main road as 'highway' (the vocabulary note)."""
    return os.getenv("SPOT_EXTRA_CHECKS", "off").strip().lower() in ("on", "1", "true", "yes")


# Descriptors that are also everyday words for something other than a searchable object
# ("in this area", "on the map", "show me a place"), or for the search location itself.
_NOT_OBJECTS = frozenset("""
    area place spot location site map city town village country region district centre center
    city center city centre downtown neighbourhood neighborhood street side way point view
    stop end corner front top middle part one ones thing things option options time day night
    distance kind type sort range radius surroundings vicinity outskirts edge border nature
    building buildings wall walls roof floor entrance exit
""".split()) | {"city center", "city centre", "point of interest"}


# Words that name no object, into which a model tends to read one ("a nice spot" -> skate park).
_VAGUE_RE = re.compile(r"\b(?:place|places|spot|spots|somewhere|location|locations|site|sites)\b",
                       re.IGNORECASE)

# Numeric properties written as a number in front of a word, without a unit.
_COUNT_RE = re.compile(r"\b(\d+(?:[.,]\d+)?)\s*(?:-\s*)?(floors?|storeys?|stories|levels?|lanes?|tiers?|decks?)\b",
                       re.IGNORECASE)
# The lower bound of a range whose unit follows the upper one: "between 20 and 30 m".
_RANGE_RE = re.compile(r"\bbetween\s+(\d+(?:[.,]\d+)?)\s+(?:and|to)\s+\d+(?:[.,]\d+)?\s*([^\W\d_]+)",
                       re.IGNORECASE)

_TOGETHER_RE = re.compile(r"\b(?:each|all|apart|of each other|from each other|from one another)\b",
                          re.IGNORECASE)
_CORNER_RE = re.compile(r"\b(?:corner|intersection|junction|crossing)\s+of\b", re.IGNORECASE)
_AT_RE = re.compile(r"([^\W\d_][\w' -]{0,40}?)\s+at\s+(?:a|an|the)\s+([^\W\d_][\w' -]{0,40})", re.IGNORECASE)


def _plain(text) -> str:
    text = unicodedata.normalize("NFKD", norm(text))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^\w ]+", "", text.replace("'", "").replace("’", ""))


def _stem(word: str) -> str:
    if word.endswith("ies") and len(word) > 4:
        word = word[:-3] + "y"
    elif word.endswith(("ches", "shes", "xes", "sses")):
        word = word[:-2]
    elif word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        word = word[:-1]
    return word[:-1] if word.endswith("y") and len(word) > 3 else word


def _stems(text) -> set[str]:
    """Words of a text in a form that survives plurals ("bakeries" ~ "bakery", "benches" ~
    "bench")."""
    return {_stem(word) for word in _plain(text).split() if len(word) >= 2}


def _metres(text) -> float | None:
    try:
        return in_metres(text)
    except (ValueError, KeyError):
        return None


def _number(text) -> float | None:
    try:
        return float(normalize_number(str(text)))
    except ValueError:
        return None


def _lengths_in_query(query: dict) -> list[float]:
    keys = ("value", "min_value") if extra_checks() else ("value",)
    found = [r.get(key) for r in query["relations"] for key in keys]
    found += [e.get("maxDistance") for e in query["entities"]]
    found += [p.get("value") for e in query["entities"] for p in e.get("properties", [])
              if p.get("value") and looks_like_distance(p["value"])]
    return [m for m in (_metres(v) for v in found if v) if m is not None]


def _numbers_in_query(query: dict) -> list[float]:
    values = [p.get("value") for e in query["entities"] for p in e.get("properties", []) if p.get("value")]
    values += [e.get("minPoints") for e in query["entities"]]
    found = []
    for value in values:
        match = re.match(r"\s*(\d+(?:[.,]\d+)?)", str(value or ""))
        number = _number(match.group(1)) if match else None
        if number is not None:
            found.append(number)
    return found


def _texts_in_query(query: dict) -> str:
    parts = area_names(query.get("area")) or [""]
    for entity in query["entities"]:
        parts.append(str(entity["name"]).removeprefix("brand:"))
        parts += [f"{p.get('name', '')} {p.get('value') or ''}" for p in entity.get("properties", [])]
    return " | ".join(_plain(p) for p in parts)


def _reported(limitations, words: str) -> bool:
    words = _plain(words)
    return any(words and (words in _plain(item.get("detail", "")) or _plain(item.get("detail", "")) in words)
               and item.get("detail") for item in limitations or [])


def _same(a: float, b: float) -> bool:
    return abs(a - b) <= 1e-6 * max(abs(a), abs(b), 1.0)


def lost_lengths(message: str, query: dict, limitations=()) -> list[str]:
    """Distances and heights the message gives that the query has nowhere."""
    have = _lengths_in_query(query)
    notes = []
    written = list(distances_in(message))
    for low, unit in _RANGE_RE.findall(message):
        try:
            written.append(f"{normalize_number(low)} {unit}")
        except ValueError:
            pass
    for distance in dict.fromkeys(written):
        metres = _metres(distance)
        if metres is None or any(_same(metres, h) for h in have) or _reported(limitations, distance):
            continue
        number = distance.split()[0]
        alone = re.compile(rf"(?<![\d.,]){re.escape(number)}(?![\d.,]*\d)")
        if any(alone.search(str(item.get("detail", ""))) for item in limitations or []):
            continue
        notes.append(f"'{distance}' is not in the query (a distance relation, a cluster's maxDistance "
                     "or a property such as height).")
    return notes


def lost_counts(message: str, query: dict, limitations=()) -> list[str]:
    """Numbers of floors, levels or lanes the message gives that no property has."""
    have = _numbers_in_query(query)
    notes = []
    for number, word in _COUNT_RE.findall(message):
        value = _number(number)
        if value is None or any(_same(value, h) for h in have) or _reported(limitations, f"{number} {word}"):
            continue
        notes.append(f"'{number} {word}' is not in the query (a property with that number).")
    return notes


def lost_objects(message: str, query: dict, limitations=()) -> list[str]:
    """Objects SPOT knows that the user wrote and the query has nowhere: an object another one
    "has", the object type next to a brand, the second of two objects."""
    descriptors = get_descriptors()
    if descriptors is None:
        return []
    in_query = _texts_in_query(query)
    query_stems = _stems(in_query)
    quoted = " ".join(m.group(0) for m in re.finditer(r"\"[^\"]*\"|“[^”]*”|'[^']{3,}'", message))
    notes = []
    for name, wrote in descriptors.scan(message).objects:
        key = norm(name)
        # A word read as a typo of an object ("contained" -> container, "tree hundred") is left
        # alone: only objects the user spelt as SPOT does (or as a plural) are checked.
        if _stems(wrote) != _stems(name) or re.search(rf"\b{re.escape(wrote)}\s+(?:hundred|thousand)\b",
                                                        message, re.IGNORECASE):
            continue
        if key in _NOT_OBJECTS or norm(wrote) in _NOT_OBJECTS or _plain(wrote) in _plain(quoted):
            continue
        # DF3: "on the bank of the canal", "the shore of the lake": the side of a line, not a bank or a shore to find
        if _SIDE_OF_RE.search(message) and norm(wrote) in _SIDE_WORDS:
            continue
        stems = _stems(name) | _stems(wrote)
        if not stems or stems & query_stems or _plain(name) in in_query or _reported(limitations, wrote):
            continue
        if _beside_line(wrote).search(message):
            notes.append(f"the user wrote '{wrote}' ('{name}', an object SPOT knows), which is not in the query. The "
                         "objects lie along, by or next to it: add it as an entity and relate each object to it with "
                         "a distance relation (the user's distance, else 200 m for 'along' or 'by', the table's for "
                         "'next to'), not contains.")
            continue
        notes.append(f"the user wrote '{wrote}' ('{name}', an object SPOT knows), which is not in the query. "
                     "If the user asked for it, add it as an entity with its relation (contains for an "
                     "object that another one has or contains), or as the object type next to a brand.")
    return notes


_SIDE_WORDS = frozenset({"bank", "banks", "shore", "shores", "edge", "side"})
_SIDE_OF_RE = re.compile(r"\b(?:banks?|shores?|edge|side)\s+of\b", re.IGNORECASE)
# a place named after "in" ("... along the Rhine in Cologne"), for a band along a line that lost it
_IN_PLACE_RE = re.compile(r"\bin\s+(?!the\b|a\b|an\b|this\b|my\b|general\b)([^\W\d_][\w'-]{2,})", re.IGNORECASE)

# DF3: a line the objects lie along ("bars along the Rhine river", "cafes by the river", "on the bank of the canal").
_LINE_NAME_RE = re.compile(r"^(?:river|stream|canal|creek|brook|coast|coastline|shore|seafront|waterfront|beach|road|"
                           r"street|avenue|motorway|highway|autobahn|railway|railway line|tram line|promenade|"
                           r"embankment|riverbank|lake|sea)$", re.IGNORECASE)


def _beside_line(wrote: str) -> re.Pattern:
    return re.compile(r"\b(?:along(?:side)?|by|beside|next to|on the (?:banks?|shores?|edge) of)\s+(?:the\s+|a\s+|an\s+)?"
                      r"(?:[\w'-]+\s+){0,2}" + re.escape(wrote) + r"\b", re.IGNORECASE)


_BY_ANY_LINE_RE = re.compile(r"\b(?:along(?:side)?|by the|on the (?:banks?|shores?|edge) of)\b", re.IGNORECASE)


def line_contains(message: str, query: dict) -> list[str]:
    """A river, road or coast that "contains" the objects: such a line contains nothing; the user meant a distance."""
    names = {e["id"]: str(e["name"]) for e in query["entities"]}
    notes = []
    area = query.get("area") or {}
    if area.get("type") == "along" and _BY_ANY_LINE_RE.search(message):
        value = _plain(area.get("value", ""))
        places = [p for p in _IN_PLACE_RE.findall(message) if _plain(p) not in value]
        if places:
            notes.append(f"the user also names the place '{places[0]}': the area is that place, and the line "
                         f"'{area.get('value')}' is an entity of its own (its name as a name property) with a distance "
                         "relation from each object to it (the user's distance, else 200 m).")
    for relation in query["relations"]:
        if relation.get("type") == "distance" and _LINE_NAME_RE.match(names.get(relation["target"], "").strip()) \
                and (str(relation.get("spatial_term", "")).lower() == "along" or _BY_ANY_LINE_RE.search(message)) \
                and (_metres(relation.get("value")) or 0) <= 50 and not distances_in(message) \
                and not re.search(r"\b(?:next to|beside|besides)\b", message, re.IGNORECASE):
            notes.append(f"entity {relation['source']} is 'along' entity {relation['target']} "
                         f"({names[relation['target']]}) at {relation.get('value')}: a river or road is measured from "
                         "its middle line, so that distance often finds nothing. Without a distance from the user, use "
                         "200 m and no spatial_term. The user did not see this check: in the reply, only say that the "
                         "objects are searched within 200 m of the line.")
        if relation.get("type") == "contains" and _LINE_NAME_RE.match(names.get(relation["source"], "").strip()):
            notes.append(f"entity {relation['source']} ({names[relation['source']]}) contains entity "
                         f"{relation['target']}: a river, road or coast contains nothing. Replace it with a distance "
                         "relation from the object to the line (the user's distance, else 200 m for 'along' or 'by'), "
                         "and keep the line.")
    return notes


def invented_parts(message: str, query: dict) -> list[str]:
    """Objects and values the user did not write, read into a vague word ("a place", "a spot")."""
    if not _VAGUE_RE.search(message):
        return []
    said = _stems(message)
    said_text = _plain(message)
    notes = []
    for entity in query["entities"]:
        name = str(entity["name"])
        if not name.lower().startswith("brand:") and not (_stems(name) & said):
            notes.append(f"entity '{name}' is not in the user's words. A vague word such as 'place' or "
                         "'spot' is no object: keep the entity only if the user's words clearly ask for "
                         "it (also in other words or another language), otherwise remove it and ask what "
                         "kind of place is meant.")
        for prop in entity.get("properties", []):
            value = str(prop.get("value") or "")
            if value and not looks_like_distance(value) and _number(value) is None \
                    and _plain(value) not in said_text and not (_stems(value) & said):
                notes.append(f"'{prop['name']} = {value}' of entity '{name}' is not in the user's words; "
                             "remove it unless the user asked for it.")
    return notes


def wrong_contains(message: str, query: dict) -> list[str]:
    """"X at Y" built as "Y contains X": 'at' is SPOT's spatial term (100 m), not containment."""
    names = {e["id"]: _stems(e["name"]) for e in query["entities"]}
    notes = []
    pairs = [(_stems(a), _stems(b)) for a, b in _AT_RE.findall(message)]
    for relation in query["relations"]:
        if relation.get("type") != "contains":
            continue
        inner, outer = names.get(relation["target"], set()), names.get(relation["source"], set())
        if any(inner & before and outer & after for before, after in pairs):
            notes.append(f"the user wrote that entity {relation['target']} is 'at' entity "
                         f"{relation['source']}: 'at' is a spatial term (a distance relation of 100 m "
                         "with spatial_term 'at'), not contains.")
    return notes


def unrelated_to_cluster(message: str, query: dict) -> list[str]:
    """"a water taxi and two war memorials, each 0.25 mi apart": the distance of a cluster that
    the user gives for all objects also relates the other objects to it."""
    if len(query["entities"]) < 2 or not _TOGETHER_RE.search(message):
        return []
    related = {r["source"] for r in query["relations"]} | {r["target"] for r in query["relations"]}
    written = [m for m in (_metres(d) for d in distances_in(message)) if m is not None]
    clusters = [e for e in query["entities"] if e["type"] == "cluster" and e.get("maxDistance")
                and any(_same(_metres(e["maxDistance"]) or -1, w) for w in written)]
    loose = [e for e in query["entities"] if e["id"] not in related and e not in clusters]
    if not clusters or not loose:
        return []
    cluster = clusters[0]
    return [f"entity {e['id']} ({e['name']}) is not related to anything. If '{cluster['maxDistance']}' "
            f"applies to all objects ('each', 'all ... apart'), also relate it to cluster {cluster['id']} "
            f"({cluster['name']}) with that distance." for e in loose]


def corner_distance(message: str, query: dict) -> list[str]:
    """"The corner of X and Y": the two streets meet, which is the relation 'intersects' (CAP-c6);
    it used to be two streets within 50 m (handover point 20), and a distance of any other length
    is as wrong now as it was then."""
    if not _CORNER_RE.search(message):
        return []
    if any(r.get("type") == "intersects" for r in query["relations"]):
        return []
    return [f"the user asks for a corner, a crossing or an intersection of two streets: relate the two "
            f"streets with type 'intersects' (they meet), not with a distance."
            for r in query["relations"] if r.get("type") == "distance" and r.get("value")][:1]


def objects_in(message: str) -> list[str]:
    """The different objects SPOT knows in a message, without words such as "area" or "place"."""
    descriptors = get_descriptors()
    if descriptors is None:
        return []
    found = []
    for name, wrote in descriptors.scan(message).objects:
        if norm(name) not in _NOT_OBJECTS and _stems(wrote) == _stems(name):
            found.append(name)
    return list(dict.fromkeys(found))


def too_many_objects(message: str, query: dict, limitations=()) -> list[dict]:
    """The too_many limit for a message with more objects than a search holds, when the model
    kept fewer without saying so (handover point 20: the tools only see what it passes on)."""
    if any(item.get("category") == "too_many" for item in limitations or []):
        return []
    objects = objects_in(message)
    if len(objects) <= MAX_ENTITIES or len(query.get("entities", [])) >= len(objects):
        return []
    in_query = _stems(_texts_in_query(query))
    left_out = [o for o in objects if not (_stems(o) & in_query)]
    return [limitation("too_many", ", ".join(left_out or objects[MAX_ENTITIES:]))]


# RL6-coverage: a name in double quotes, a count of objects, a house number and a relation the query lost.
_DOUBLE_QUOTED_RE = re.compile(r'"([^"]{2,80})"|\u201c([^\u201d]{2,80})\u201d|\u201e([^\u201c\u201d]{2,80})[\u201c\u201d]|'
                               r'\u00ab\s?([^\u00bb]{2,80}?)\s?\u00bb')
_COUNT_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
                "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20}
# "line 66", "tram 7", "the A 3", "top 3", "number 5": a number that names or ranks, not a count of objects
_NOT_A_COUNT_RE = re.compile(r"(?:\b(?:line|lines|tram|bus|route|number|no|nr|top|platform|gate|exit|level|floor|"
                             r"house|a|b|l|k)\.?|#)\s*$", re.IGNORECASE)
_HOUSE_NUMBER_RE = re.compile(r"\bhouse\s*-?\s*number\s+(?:is\s+|of\s+)?(\d+\s?[a-z]?)\b|\bhousenumber\s+(\d+\s?[a-z]?)\b",
                              re.IGNORECASE)


def lost_quotes(message: str, query: dict, limitations=()) -> list[str]:
    """A name the user wrote in double quotes ("a cafe called \"Blue Door\"") that the query has nowhere: as a
    name or brand, a street, the place. Quotes in a message are almost always a name."""
    in_query = _texts_in_query(query)
    notes = []
    for match in _DOUBLE_QUOTED_RE.finditer(message):
        wrote = next(g for g in match.groups() if g).strip()
        plain = _plain(wrote).strip()
        # seconds of a coordinate (14°49'48"), a text without letters
        if not re.search(r"[^\W\d_]{2}", wrote) or re.search(r"\d\s*[°º'′]", wrote):
            continue
        if not plain or plain in in_query or _reported(limitations, wrote):
            continue
        # a name test with a wildcard keeps a part of it ("starts with \"Zren\"" -> "Zren*")
        if any(len(part) >= 2 and part in plain for part in in_query.replace("|", " ").split()
               if len(part) >= max(2, len(plain) // 2)):
            continue
        notes.append(f"the user wrote \"{wrote}\" in quotes, which is nowhere in the query. A quoted text is "
                     "almost always a name: add it where the message puts it (the name or brand of an object, a "
                     "street, the place), unless it is already there in another form.")
    return notes


def _count_before(message: str, wrote: str) -> int | None:
    """The number the user put right before an object ("3 benches", "two red benches"), if any."""
    pattern = re.compile(r"(?<![\w.,])(\d{1,2}|" + "|".join(_COUNT_WORDS) + r")\s+(?:[^\W\d_][\w'-]*\s+){0,2}?"
                         + re.escape(wrote) + r"\b", re.IGNORECASE)
    for match in pattern.finditer(message):
        before = message[:match.start()]
        if _NOT_A_COUNT_RE.search(before) or re.match(r"\s*(?:" + "|".join(
                ["m", "km", "ft", "mi", "yd", "meters?", "metres?", "miles?", "feet", "yards?", "minutes?", "min",
                 "hours?", "%", "percent", "storeys?", "stories", "floors?", "levels?", "lanes?", "stars?"]) + r")\b",
                message[match.end(1):], re.IGNORECASE):
            continue
        between = message[match.end(1):match.end()].lower()
        if re.search(r"\b(?:nearest|closest|biggest|largest|longest|shortest|smallest|tallest|best|first|last)\b",
                     between):
            continue
        number = match.group(1).lower()
        value = int(number) if number.isdigit() else _COUNT_WORDS[number]
        if 2 <= value <= 50:
            return value
    return None


def lost_clusters(message: str, query: dict, limitations=()) -> list[str]:
    """"three benches", "2 power cables": a number of the same object is ONE entity of type cluster with that
    minPoints. Read when no entity of that object carries the number (as minPoints, a count of a relation or a
    top n)."""
    descriptors = get_descriptors()
    if descriptors is None:
        return []
    counts = {r.get(key) for r in query["relations"] for key in ("min_count", "max_count")}
    counts |= {e.get("top", {}).get("n") for e in query["entities"]}
    notes = []
    for name, wrote in descriptors.scan(message).objects:
        if norm(name) in _NOT_OBJECTS or norm(wrote) in _NOT_OBJECTS or _stems(wrote) != _stems(name):
            continue
        number = _count_before(message, wrote)
        if number is None or number in counts or _reported(limitations, wrote):
            continue
        stems = _stems(name) | _stems(wrote)
        same = [e for e in query["entities"] if _stems(str(e["name"]).removeprefix("brand:")) & stems
                and not (_stems(str(e["name"])) - stems)]
        if not same or any(e.get("type") == "cluster" and e.get("minPoints") == number for e in same):
            continue
        what = (f"{len(same)} separate entities" if len(same) > 1
                else f"entity {same[0]['id']} ({same[0]['name']}) of type {same[0].get('type', 'nwr')}")
        notes.append(f"the user asks for {number} '{wrote}' and the query has {what}. A number of the same object "
                     f"is ONE entity of type cluster with minPoints {number} (keep its relations), unless the "
                     "number belongs to something else.")
    return notes


def lost_house_numbers(message: str, query: dict, limitations=()) -> list[str]:
    """"... with house number 12": the number is a property of the object, often lost in a long message."""
    values = " ".join(str(p.get("value") or "") for e in query["entities"] for p in e.get("properties", []))
    values += " " + " ".join(area_names(query.get("area")))
    notes = []
    for match in _HOUSE_NUMBER_RE.finditer(message):
        number = (match.group(1) or match.group(2)).replace(" ", "")
        if re.search(rf"(?<!\d){re.escape(number)}(?!\d)", values.replace(" ", ""), re.IGNORECASE) \
                or _reported(limitations, number):
            continue
        notes.append(f"the user gives the house number {number}, which is not in the query: a property "
                     f"'house number' = {number} of the object that has it.")
    return notes


def unrelated_entities(message: str, query: dict) -> list[str]:
    """An object linked to nothing while the others are related: a second relation the message gives ("near a
    church and a station") was left out. Which relation is not named here: the message says it."""
    if not query["relations"] or len(query["entities"]) < 2:
        return []
    related = {r["source"] for r in query["relations"]} | {r["target"] for r in query["relations"]}
    return [f"entity {e['id']} ({e['name']}) is related to nothing, while the other objects are. If the message "
            "relates it to another object, add that relation as the message gives it (its distance, spatial word "
            "or contains); an object the user wants on its own stays as it is."
            for e in query["entities"] if e["id"] not in related]


def missing_parts(message: str, query: dict, limitations=()) -> list[str]:
    """Everything above, for a query that a turn built from `message`."""
    if not query.get("entities"):
        return []
    return [*lost_lengths(message, query, limitations), *lost_counts(message, query, limitations),
            *lost_objects(message, query, limitations), *invented_parts(message, query),
            *wrong_contains(message, query), *line_contains(message, query), *unrelated_to_cluster(message, query),
            *corner_distance(message, query), *(extra_parts(message, query, limitations) if extra_checks() else [])]


def extra_parts(message: str, query: dict, limitations=()) -> list[str]:
    """The RL6 checks (SPOT_EXTRA_CHECKS)."""
    return [*lost_quotes(message, query, limitations), *lost_clusters(message, query, limitations),
            *lost_house_numbers(message, query, limitations),
            *(unrelated_entities(message, query) if not unrelated_to_cluster(message, query) else [])]
