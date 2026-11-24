"""Broad categories for the All games screen, from a game's <genre> text.

Scrapers write genres many ways ("Platform / Run & Jump", "Beat'em Up",
"Fighting / Versus"), so each category lists lowercase keywords; the first
category with a keyword found in the genre wins. Order here is display order.
"""

from __future__ import annotations

import re

CATEGORIES = (
    ("Beat 'em ups", ("beat", "brawler")),
    ("Fighting", ("fight", "versus", "vs.")),
    ("Platformers", ("platform", "run & jump", "run and jump")),
    ("Shooters", ("shoot", "shmup", "gun")),
    ("Sports", ("sport", "basketball", "football", "soccer", "hockey", "baseball",
                "golf", "tennis", "skate", "surf", "wrestl", "boxing")),
    ("Racing", ("racing", "race", "driving")),
    ("Adventure", ("adventure", "rpg", "role")),
    ("Puzzle & party", ("puzzle", "board", "quiz", "party", "trivia", "card", "casino")),
    ("Compilations", ("compilation", "collection")),
    ("Action", ("action", "maze", "arcade", "climb")),
)

OTHER = "More games"

_SPACES = re.compile(r"\s+")


def category_for(genre: str) -> str:
    g = _SPACES.sub(" ", (genre or "").lower().replace("'", "").replace("’", ""))
    if not g.strip():
        return OTHER
    for name, keywords in CATEGORIES:
        for kw in keywords:
            if kw.replace("'", "") in g:
                return name
    return OTHER


def order() -> list:
    return [name for name, _ in CATEGORIES] + [OTHER]
