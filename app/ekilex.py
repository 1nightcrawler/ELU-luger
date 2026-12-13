import json
import re
import urllib.parse
import urllib.request
from pathlib import Path


API_BASE_URL = "https://ekilex.ee/api"

# Pre-fetched lookups (see scripts/build_word_cache.py), so word lookup also
# works without internet. Keys are lower-case words.
CACHE_PATH = Path(__file__).resolve().parents[1] / "content" / "demo" / "word_cache.json"
_cache = None


def cache_key(word):
    return word.strip("'’-").lower()


def get_cache():
    global _cache
    if _cache is None:
        try:
            _cache = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            _cache = {}
    return _cache


def words_in_text(text):
    """Unique words of a text, in order, as cache keys (same rules as the reader)."""
    seen = []
    for token in re.findall(r"[\w'’\-]+", text):
        word = cache_key(token)
        if word and not word.isdigit() and word not in seen:
            seen.append(word)
    return seen


def get_json(path, api_key):
    request = urllib.request.Request(
        f"{API_BASE_URL}{path}",
        headers={"ekilex-api-key": api_key, "Accept": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def lookup_word(word, api_key):
    encoded_word = urllib.parse.quote(word, safe="")
    forms = get_json(f"/form/search/{encoded_word}", api_key)
    results = []
    seen_word_ids = set()

    for form in forms:
        if form.get("lang") != "est":
            continue
        word_id = form.get("wordId")
        if word_id is None or word_id in seen_word_ids:
            continue
        seen_word_ids.add(word_id)

        details = get_json(f"/word/details/{word_id}", api_key)
        lemma = form.get("wordValue") or (details.get("word") or {}).get("wordValue")
        definitions = []
        for lexeme in details.get("lexemes", []):
            meaning = lexeme.get("meaning") or {}
            for definition in meaning.get("definitions", []):
                value = definition.get("value")
                if definition.get("lang") == "est" and value and value not in definitions:
                    definitions.append(value)
        results.append({"lemma": lemma, "definitions": definitions})

    return results