"""Session 9 of the reliability plan: fewer tool choices per turn (RL9-tool-subsets, invented messages).

With SPOT_TOOL_SUBSETS=on, a round whose query is still empty is offered only new_query, decline and
report_limitations (and show_on_map on the turns that get it); a round with a query is offered every tool. Off (the
default), every round is offered every tool, as before.
"""

import copy
import json
from types import SimpleNamespace

import pytest

from spot_chat.agent import ReplyEvent, run_turn
from spot_chat.config import Settings
from spot_chat.query import empty_query
from spot_chat.tools import START_TOOLS, TOOLS, offered_tools, tool_specs
from testsets.cases import load_file, set_files

BUILT = {"area": {"type": "area", "value": "Bonn"}, "entities": [{"id": 0, "name": "cafe", "type": "nwr"}],
         "relations": []}
AREA_ONLY = {"area": {"type": "area", "value": "Bonn"}, "entities": [], "relations": []}
EDIT_TOOLS = [name for name in TOOLS if name not in START_TOOLS]


@pytest.fixture
def subsets(monkeypatch):
    monkeypatch.setenv("SPOT_TOOL_SUBSETS", "on")


def names(specs):
    return [spec["function"]["name"] for spec in specs]


# --- the subsets -------------------------------------------------------------------------------------------------------

def test_off_by_default_every_round_gets_every_tool(monkeypatch):
    monkeypatch.delenv("SPOT_TOOL_SUBSETS", raising=False)
    assert offered_tools(empty_query()) == tuple(TOOLS)
    assert tool_specs(names=offered_tools(empty_query())) == tool_specs()   # byte for byte the specs as before
    assert json.dumps(tool_specs(True, True, names=offered_tools(BUILT))) == json.dumps(tool_specs(True, True))


def test_an_empty_query_gets_only_the_tools_that_start_or_answer(subsets):
    assert offered_tools(empty_query()) == START_TOOLS == ("new_query", "decline", "report_limitations")
    assert names(tool_specs(names=offered_tools(empty_query()))) == list(START_TOOLS)
    # the finer terms' fields still reach new_query
    extended = tool_specs(True, names=offered_tools(empty_query()))
    relation = extended[0]["function"]["parameters"]["properties"]["relations"]["items"]["properties"]
    assert "min_value" in relation


@pytest.mark.parametrize("query", [BUILT, AREA_ONLY])
def test_a_query_or_an_area_gets_every_tool(subsets, query):
    assert offered_tools(query) == tuple(TOOLS)
    assert names(tool_specs(names=offered_tools(query))) == list(TOOLS)


# --- the agent's rounds ------------------------------------------------------------------------------------------------

class FakeLLM:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(copy.deepcopy(kwargs))
        return SimpleNamespace(choices=[SimpleNamespace(message=self.responses.pop(0))])


def call(name, arguments, index=0):
    return SimpleNamespace(id=f"c{index}", type="function",
                           function=SimpleNamespace(name=name, arguments=json.dumps(arguments)))


NEW_QUERY = {"area": {"type": "area", "value": "Bonn"}, "entities": [{"id": 0, "name": "cafe", "type": "nwr"}],
             "relations": []}


def play(llm, query, message="cafes in Bonn"):
    return list(run_turn(llm, Settings(api_key="x", base_url=None, model="fake"), [], message, query))


def test_the_first_round_of_a_new_search_gets_the_subset_and_the_next_every_tool(subsets):
    llm = FakeLLM([
        SimpleNamespace(content=None, tool_calls=[call("new_query", NEW_QUERY)]),
        SimpleNamespace(content="I've set up a search for cafes in Bonn.", tool_calls=None),
    ])
    events = play(llm, empty_query())
    assert names(llm.calls[0]["tools"]) == list(START_TOOLS)
    assert names(llm.calls[1]["tools"]) == list(TOOLS)       # the query exists now: edits are possible
    assert isinstance(events[-1], ReplyEvent) and events[-1].query["entities"][0]["name"] == "cafe"


def test_an_edit_turn_gets_every_tool(subsets):
    llm = FakeLLM([SimpleNamespace(content="Fine.", tool_calls=None)])
    play(llm, copy.deepcopy(BUILT), "thanks")
    assert names(llm.calls[0]["tools"]) == list(TOOLS)


def test_off_the_first_round_gets_every_tool(monkeypatch):
    monkeypatch.setenv("SPOT_TOOL_SUBSETS", "off")
    llm = FakeLLM([
        SimpleNamespace(content=None, tool_calls=[call("new_query", NEW_QUERY)]),
        SimpleNamespace(content="I've set up a search for cafes in Bonn.", tool_calls=None),
    ])
    play(llm, empty_query())
    assert names(llm.calls[0]["tools"]) == list(TOOLS)


def test_an_edit_tool_called_anyway_on_an_empty_query_still_runs(subsets):
    """The subset only narrows what is offered; a call of another tool is executed as before."""
    llm = FakeLLM([
        SimpleNamespace(content=None, tool_calls=[call("add_entities", {"entities": [{"name": "cafe"}]})]),
        SimpleNamespace(content="Added cafes.", tool_calls=None),
    ])
    events = play(llm, empty_query(), "cafes")
    assert events[-1].query["entities"][0]["name"] == "cafe"


# --- every gold turn of the behaviour sets and the dialogues still has its tool on offer ------------------------------

def _needed(expect, start_empty) -> set:
    needed = set(expect.uses)
    if expect.refusal:
        needed.add("decline")
    if expect.limitations:
        needed.add("report_limitations")
    if start_empty and (isinstance(expect.query, dict) or expect.query == "any"):
        needed.add("new_query")
    return needed


def _gold_turns():
    for path in set_files():
        _, _, cases = load_file(path)
        for case in cases:
            start = case.query
            for index, turn in enumerate(case.turns):
                if turn.set_query is not None:
                    start = turn.set_query
                yield f"{path.stem}:{case.id}:{index}", start, turn.expect
                if isinstance(turn.expect.query, dict) or turn.expect.query == "any":
                    start = BUILT          # a query exists after this turn (its exact form does not matter here)
                elif turn.expect.query == "empty":
                    start = empty_query()


def test_every_gold_turn_has_its_tools_on_offer(subsets):
    turns = list(_gold_turns())
    assert len(turns) > 200
    missing = []
    for where, start, expect in turns:
        offered = set(offered_tools(start))
        lacking = _needed(expect, offered == set(START_TOOLS)) - offered
        if lacking:
            missing.append(f"{where}: {sorted(lacking)}")
    assert not missing, missing


# --- RL9-show-objects: "show me <Objects>" written with a capital letter is a search, not a place ---------------------

from spot_chat.focus import focus_place, place_candidate


@pytest.mark.parametrize("message", ["show me Bars", "Show me Italian restaurants", "Show me Pharmacies",
                                     "show me Hotels on the map", "Show me Bakeries please"])
def test_show_me_objects_with_a_capital_letter_is_a_search(message):
    assert focus_place(message) is None
    assert place_candidate(message, True) is None


@pytest.mark.parametrize("message, place", [("Show me Paris", "Paris"), ("show me Central Park", "Central Park"),
                                            ("show me Siegburg on the map", "Siegburg"),
                                            ("Show me the Cathedral", "Cathedral"), ("show me Охрид", "Охрид")])
def test_show_me_a_place_still_moves_the_map(message, place):
    assert focus_place(message) == place
