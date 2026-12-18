"""Text cleaning for the normalization pipeline (stage 1). Pure functions, no DB."""
import re
import unicodedata

UNITS = (
    "tablespoons?|teaspoons?|tbsp|tsp|cups?|grams?|kg|g|oz|ounces?|lbs?|pounds?|"
    "ml|l|liters?|pieces?|slices?|cloves?|cans?|pinch(?:es)?|dash(?:es)?"
)
QUANTITY_RE = re.compile(rf"^\s*\d+(?:[./]\d+)?\s*(?:(?:{UNITS})\b\.?)?\s*(?:of\s+)?")

# Words that describe preparation, not identity. ("whole" is deliberately absent: "whole wheat".)
DESCRIPTORS = {
    "fresh", "organic", "raw", "chopped", "diced", "sliced", "minced",
    "large", "small", "medium", "cooked", "frozen", "dried", "baked",
}
SPELLING = {"soya": "soy", "yoghurt": "yogurt"}

_PAREN_RE = re.compile(r"\(([^)]*)\)")


def _clean_part(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    text = QUANTITY_RE.sub("", text)
    text = re.sub(r"[^a-z0-9 ]+", " ", text)  # punctuation and hyphens become spaces
    words = [SPELLING.get(w, w) for w in text.split() if w not in DESCRIPTORS]
    return " ".join(words)


def clean_text(raw: str) -> str:
    """Clean a single string with no parenthetical handling (used for stored aliases)."""
    return _clean_part(raw)


def singularize(text: str) -> str:
    """Naive singular form of the last word. Only used as an extra lookup variant."""
    if not text:
        return text
    *head, last = text.split(" ")
    if len(last) > 3:
        if last.endswith("ies"):
            last = last[:-3] + "y"
        elif last.endswith(("ses", "xes", "zes", "ches", "shes")):
            last = last[:-2]
        elif last.endswith("s") and not last.endswith(("ss", "us", "is")):
            last = last[:-1]
    return " ".join([*head, last])


def candidates(raw: str) -> list[str]:
    """Cleaned lookup candidates for a raw string, best first.

    "lecithin (soy)" -> ["soy lecithin", "lecithin", "soy"], so allergen info
    inside parentheses is pulled out (stage 1). Each candidate is followed by
    its singular form.
    """
    inner = " ".join(_PAREN_RE.findall(raw))
    main = _PAREN_RE.sub(" ", raw)
    parts = [f"{inner} {main}", main, inner] if inner.strip() else [main]

    out: list[str] = []
    for part in parts:
        cleaned = _clean_part(part)
        for variant in (cleaned, singularize(cleaned)):
            if variant and variant not in out:
                out.append(variant)
    return out


def clean(raw: str) -> str:
    """Primary cleaned form of a raw string, or '' if nothing is left."""
    found = candidates(raw)
    return found[0] if found else ""


def split_ingredients(text: str) -> list[str]:
    """Split on commas/semicolons/newlines, ignoring separators inside parentheses."""
    items: list[str] = []
    depth = 0
    current: list[str] = []
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch in ",;\n" and depth == 0:
            items.append("".join(current))
            current = []
        else:
            current.append(ch)
    items.append("".join(current))
    return [i.strip() for i in items if i.strip()]

