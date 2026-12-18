import pytest

from app.models.text import candidates, clean, singularize, split_ingredients


@pytest.mark.parametrize("raw,expected", [
    ("Soy Lecithin", "soy lecithin"),
    ("  SOYA   lecithin ", "soy lecithin"),
    ("2 tbsp butter", "butter"),
    ("200g chicken", "chicken"),
    ("1/2 cup of flour", "flour"),
    ("fresh organic tomato!", "tomato"),
    ("all-purpose flour", "all purpose flour"),
    ("Yoghurt", "yogurt"),
    ("lecithin (soy)", "soy lecithin"),
    ("whole wheat", "whole wheat"),
    ("", ""),
    ("   ", ""),
])
def test_clean(raw, expected):
    assert clean(raw) == expected


def test_parenthetical_candidates_include_main_and_inner():
    assert candidates("lecithin (soy)") == ["soy lecithin", "lecithin", "soy"]


def test_irrelevant_parenthetical_falls_back_to_main():
    assert "chicken" in candidates("chicken (organic)")


@pytest.mark.parametrize("word,expected", [
    ("peanuts", "peanut"), ("berries", "berry"), ("peaches", "peach"),
    ("egg whites", "egg white"), ("hummus", "hummus"), ("grass", "grass"), ("gas", "gas"),
])
def test_singularize(word, expected):
    assert singularize(word) == expected


def test_split_respects_parentheses():
    assert split_ingredients("flour, lecithin (soy, corn), eggs\nmilk;salt") == [
        "flour", "lecithin (soy, corn)", "eggs", "milk", "salt",
    ]


def test_split_ignores_blanks():
    assert split_ingredients(" , ,, ") == []
