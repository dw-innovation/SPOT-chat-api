"""R2 review of the reliability plan: two bugs of sessions 4 and 5 found by reading the code (invented messages).

RL4-focus: the address pattern took the words before a street as part of its name, so "Show me Hauptstraße 5" moved
the map to "Show me Hauptstraße 5" and "Restaurants Kaiserstrasse 7" (a search) moved the map and built nothing.
RL5-lang: one little word that several languages share ("de") named Portuguese for a Spanish or French message.
"""

import pytest

from spot_chat.focus import focus_place
from spot_chat.language import language_hint, message_language


@pytest.mark.parametrize("message, place", [
    ("Show me Hauptstraße 5", "Hauptstraße 5"),
    ("Wo liegt Hauptstraße 5", "Hauptstraße 5"),
    ("What is at Hauptstrasse 5, Bonn", "Hauptstrasse 5, Bonn"),
])
def test_a_verb_before_an_address_is_not_part_of_the_place(message, place):
    assert focus_place(message) == place


@pytest.mark.parametrize("message", [
    "Restaurants Kaiserstrasse 7",
    "Bakeries Hauptstrasse 5",
    "Cafes Hauptstraße 5 Bonn",
    "Hotels at Hauptstrasse 5",
    "Kaiserstrasse 7 Bonn cafes",
])
def test_objects_next_to_an_address_are_a_search(message):
    assert focus_place(message) is None


@pytest.mark.parametrize("message", [
    "Kaiserstrasse 7, Troisdorf",
    "Hohe Straße 1 Köln",
    "Poppelsdorfer Allee 1, 53115 Bonn",
    "12 Baker Street, London",
    "Park Avenue 5",
])
def test_addresses_alone_still_move_the_map(message):
    assert focus_place(message) == message


@pytest.mark.parametrize("message", ["Farmacias de guardia", "Pharmacies de garde", "Bares de tapas"])
def test_one_shared_little_word_names_no_language(message):
    assert message_language(message) == (None, False)
    assert language_hint(message) == ""


def test_two_little_words_still_name_the_language():
    assert message_language("¿Dónde hay farmacias en Madrid?") == ("es", True)
    assert message_language("Où sont les pharmacies?") == ("fr", True)
