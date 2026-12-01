"""Session 6 of the reliability plan: check and repair (invented sentences only).

RL6-repair    the coverage check's repair round is recorded: the notes it showed the model and those still true of
              the final query, on the reply event, in evaluate.py's rows and in the API's log line (counts only)
RL6-coverage  the check also reads a name in double quotes, a number of the same object (a cluster), a house number
              and an object related to nothing while the others are; none of them fires on the official gold
RL6-terms     a distance range or a minimum distance on its own, in German and in French, gets the finer terms (the
              note and the relation's min_value / negate fields)
RL6-main-road "main road", "busy road" and the like are the object 'highway', not every road
The last three did not meet the keep rule in the session's A/B: they run behind SPOT_EXTRA_CHECKS (off by default).
"""

import copy
import json
import logging
from types import SimpleNamespace

from fastapi.testclient import TestClient

import pytest

import api
import evaluate
from spot_chat.agent import ReplyEvent, run_turn
from spot_chat.config import Settings
from spot_chat.coverage import (lost_clusters, lost_house_numbers, lost_quotes, missing_parts,
                                unrelated_entities)
from spot_chat.prompts import descriptor_hint, terms_hint, terms_wanted, user_turn
from spot_chat.query import empty_query
from spot_chat.tools import tool_specs

CLIENT = TestClient(api.app)


@pytest.fixture(autouse=True)
def _extra_checks_on(monkeypatch):
    monkeypatch.setenv("SPOT_EXTRA_CHECKS", "on")
SETTINGS = Settings(api_key="x", base_url=None, model="fake")


class FakeLLM:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(copy.deepcopy(kwargs))
        return SimpleNamespace(choices=[SimpleNamespace(message=self.responses.pop(0))])


def _call(name, args):
    return SimpleNamespace(content=None, tool_calls=[
        SimpleNamespace(id="call_0", function=SimpleNamespace(name=name, arguments=json.dumps(args)))])


def _text(text):
    return SimpleNamespace(content=text, tool_calls=None)


def _new_query(*names, relations=()):
    return _call("new_query", {"area": {"type": "area", "value": "Lindenfeld"},
                               "entities": [{"id": i, "name": n} for i, n in enumerate(names)],
                               "relations": list(relations)})


# --- RL6-repair ------------------------------------------------------------------------------------------------------

MESSAGE = "bakeries within 300 m of a tram stop in Lindenfeld"
LOST = _new_query("bakery", "tram stop", relations=[{"source": 0, "target": 1, "type": "distance", "value": "50 m"}])
FIX = _call("update_relation", {"source": 0, "target": 1, "value": "300 m"})


def _reply(llm, message=MESSAGE):
    return [e for e in run_turn(llm, SETTINGS, [], message, empty_query()) if isinstance(e, ReplyEvent)][-1]


def test_rl6_repair_a_repair_round_that_fixes_records_its_notes_and_none_left():
    reply = _reply(FakeLLM([LOST, _text("Done."), FIX, _text("Searching within 300 m.")]))
    assert any("300 m" in note for note in reply.repair_notes)
    assert reply.repair_left == []


def test_rl6_repair_a_repair_round_that_does_not_fix_records_what_is_left():
    reply = _reply(FakeLLM([LOST, _text("Done."), _text("Kept as it is.")]))
    assert reply.repair_notes and reply.repair_left == reply.repair_notes


def test_rl6_repair_no_round_no_record():
    right = _new_query("bakery", "tram stop", relations=[{"source": 0, "target": 1, "type": "distance",
                                                          "value": "300 m"}])
    reply = _reply(FakeLLM([right, _text("Searching.")]))
    assert reply.repair_notes == [] and reply.repair_left == []


def test_rl6_repair_evaluate_keeps_the_round(monkeypatch):
    llm = FakeLLM([LOST, _text("Done."), _text("Kept as it is.")])
    run = evaluate.run_sentence(llm, SETTINGS, MESSAGE, None, False, retries=0)
    assert run["repair_notes"] and run["repair_left"]


def test_rl6_repair_the_api_logs_the_round_as_counts(monkeypatch, caplog):
    llm = FakeLLM([LOST, _text("Done."), FIX, _text("Searching within 300 m.")])
    monkeypatch.setattr(api, "client", llm)
    with caplog.at_level(logging.INFO, logger="spot.api"):
        response = CLIENT.post("/chat", json={"message": MESSAGE, "history": []})
    assert response.status_code == 200
    line = next(r.getMessage() for r in caplog.records if "chat outcome=" in r.getMessage())
    assert line.endswith("repair=1/0") and "Lindenfeld" not in line


# --- RL6-coverage ----------------------------------------------------------------------------------------------------

def _q(*entities, relations=(), area="Lindenfeld"):
    return {"area": {"type": "area", "value": area},
            "entities": [{"id": i, "type": "nwr", **e} for i, e in enumerate(entities)],
            "relations": [dict(r) for r in relations]}


def test_rl6_coverage_a_quoted_name_lost_is_noted():
    message = 'a bakery called "Goldene Brezel" near the town hall of Lindenfeld'
    lost = _q({"name": "bakery"}, {"name": "town hall"},
              relations=[{"source": 0, "target": 1, "type": "distance", "value": "100 m"}])
    assert any('"Goldene Brezel"' in n for n in lost_quotes(message, lost))
    kept = copy.deepcopy(lost)
    kept["entities"][0]["properties"] = [{"name": "name", "operator": "~", "value": "Goldene Brezel"}]
    assert lost_quotes(message, kept) == []


def test_rl6_coverage_a_quoted_part_of_a_name_and_a_brand_count_as_kept():
    starts = _q({"name": "kiosk", "properties": [{"name": "name", "operator": "~", "value": "Mond*"}]})
    assert lost_quotes('a kiosk whose name starts with "Mond"', starts) == []
    brand = _q({"name": "brand:Kaffee Kranz"})
    assert lost_quotes('a place called "Kaffee Kranz" in Lindenfeld', brand) == []
    assert lost_quotes('14°49\'48" n 42°57\'17" e', _q({"name": "bench"})) == []


@pytest.mark.parametrize("message,number", [
    ("four benches next to each other in the Stadtpark", 4),
    ("a kiosk within 200 m of 3 fountains", 3),
    ("two old water towers in Lindenfeld", 2),
])
def test_rl6_coverage_a_number_of_the_same_object_is_a_cluster(message, number):
    name = {4: "bench", 3: "fountain", 2: "water tower"}[number]
    nwr = _q({"name": name})
    assert any(f"minPoints {number}" in n for n in lost_clusters(message, nwr))
    cluster = _q({"name": name, "type": "cluster", "minPoints": number, "maxDistance": "50 m"})
    assert lost_clusters(message, cluster) == []


def test_rl6_coverage_two_copies_of_one_object_are_noted_as_a_cluster():
    message = "a hotel within 300 m of two windmills in Lindenfeld"
    copies = _q({"name": "hotel"}, {"name": "windmill"}, {"name": "windmill"},
                relations=[{"source": 0, "target": 1, "type": "distance", "value": "300 m"},
                           {"source": 0, "target": 2, "type": "distance", "value": "300 m"}])
    assert any("2 separate entities" in n for n in lost_clusters(message, copies))


@pytest.mark.parametrize("message", [
    "bus line 66 near the market square",          # a line's number
    "a hotel with 3 floors",                       # a number of floors, not of objects
    "the 3 biggest parks in Lindenfeld",           # top n
    "a cafe within 2 km of a lake",                # a distance
])
def test_rl6_coverage_numbers_that_count_no_objects_are_left_alone(message):
    query = _q({"name": "bus stop"}, {"name": "hotel"}, {"name": "park"}, {"name": "cafe"}, {"name": "lake"})
    assert lost_clusters(message, query) == []


def test_rl6_coverage_a_count_of_a_relation_is_kept():
    message = "a school with at least 3 bus stops within 200 m"
    query = _q({"name": "school"}, {"name": "bus stop"},
               relations=[{"source": 0, "target": 1, "type": "distance", "value": "200 m", "min_count": 3}])
    assert lost_clusters(message, query) == []


def test_rl6_coverage_a_house_number_lost_is_noted():
    message = "a pharmacy with house number 17 near a tram stop"
    lost = _q({"name": "pharmacy"}, {"name": "tram stop"},
              relations=[{"source": 0, "target": 1, "type": "distance", "value": "100 m"}])
    assert any("house number 17" in n for n in lost_house_numbers(message, lost))
    lost["entities"][0]["properties"] = [{"name": "house number", "operator": "~", "value": "17"}]
    assert lost_house_numbers(message, lost) == []


def test_rl6_coverage_an_object_left_unrelated_is_noted_without_naming_a_relation():
    message = "a playground behind a library and a swimming pool in Lindenfeld"
    lost = _q({"name": "playground"}, {"name": "library"}, {"name": "swimming pool"},
              relations=[{"source": 0, "target": 1, "type": "distance", "value": "100 m"}])
    notes = unrelated_entities(message, lost)
    assert len(notes) == 1 and "entity 2 (swimming pool)" in notes[0]
    assert "contains" in notes[0] and "100 m" not in notes[0]      # the note names no relation of its own
    assert unrelated_entities("a library and a swimming pool in Lindenfeld",
                              _q({"name": "library"}, {"name": "swimming pool"})) == []


def test_rl6_coverage_the_new_checks_are_part_of_missing_parts_and_the_repair_round():
    message = 'a kiosk called "Eckladen" in Lindenfeld'
    llm = FakeLLM([_new_query("kiosk"), _text("Done."),
                   _call("add_properties", {"entity_id": 0, "properties": [
                       {"name": "name", "operator": "~", "value": "Eckladen"}]}),
                   _text("Searching for the kiosk Eckladen.")])
    reply = _reply(llm, message)
    assert any("Eckladen" in n for n in reply.repair_notes) and reply.repair_left == []
    assert missing_parts(message, reply.query) == []


def test_rl6_coverage_a_range_lower_bound_in_min_value_counts():
    message = "cafes between 150 and 400 m from a bank in Lindenfeld"
    query = _q({"name": "cafe"}, {"name": "bank"},
               relations=[{"source": 0, "target": 1, "type": "distance", "value": "400 m", "min_value": "150 m"}])
    assert not any("150 m" in n for n in missing_parts(message, query))


# --- RL6-terms -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("message", [
    "and now only between 120 and 280 m",
    "bakeries 150 to 350 m away from the station",
    "Apotheken, die mehr als 400 Meter von einer Schule entfernt sind",
    "Kioske zwischen 50 und 150 m vom Bahnhof",
    "des boulangeries à plus de 300 m d'une école",
    "des cafés entre 100 et 200 m de la gare",
])
def test_rl6_terms_ranges_and_minimum_distances_get_the_finer_terms(message):
    assert terms_wanted(message) and "min_value" in terms_hint(message)
    relation = next(s for s in tool_specs(True) if s["function"]["name"] == "add_relations")
    assert "min_value" in json.dumps(relation)


def test_rl6_terms_a_height_range_is_not_a_distance_range():
    assert not terms_wanted("a tower between 20 and 30 m high")


# --- RL6-main-road ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("message,words", [
    ("schools not within 100 m of a main road in Lindenfeld", "main road"),
    ("a quiet park away from busy roads", "busy roads"),
    ("Spielplätze weit weg von Hauptverkehrsstraßen", "Hauptverkehrsstraßen"),
])
def test_rl6_main_road_a_main_road_is_the_highway(message, words):
    hint = descriptor_hint(message)
    assert f'"{words}" is the object \'highway\'' in hint
    assert "objects: road" not in hint and ", road" not in hint
    assert words in user_turn(message, empty_query())


def test_rl6_main_road_a_road_alone_keeps_road():
    assert "highway" not in descriptor_hint("cafes within 50 m of a road in Lindenfeld")


# --- RL6-setting -----------------------------------------------------------------------------------------------------

def test_rl6_setting_off_by_default_nothing_changes(monkeypatch):
    monkeypatch.delenv("SPOT_EXTRA_CHECKS")
    assert not terms_wanted("and now only between 120 and 280 m")
    assert "highway" not in descriptor_hint("schools not within 100 m of a main road in Lindenfeld")
    lost = _q({"name": "kiosk"}, {"name": "bench"}, {"name": "fountain"},
              relations=[{"source": 0, "target": 1, "type": "distance", "value": "100 m"}])
    assert missing_parts('a kiosk called "Eckladen" near a bench and three fountains, house number 4', lost) == []
