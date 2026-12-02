import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

from dotenv import load_dotenv


API_BASE_URL = "https://ekilex.ee/api"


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


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(
        description="Look up a word's lemma and definitions in the Ekilex API."
    )
    parser.add_argument("word", help="word or inflected form to look up")
    parser.add_argument(
        "--top",
        type=int,
        metavar="N",
        help="show only the first N definitions (default: show all)",
    )
    args = parser.parse_args()
    if args.top is not None and args.top < 1:
        parser.error("--top must be a positive number")

    api_key = os.getenv("EKILEX_API_KEY")
    if not api_key:
        parser.error("set EKILEX_API_KEY in .env or your environment")

    try:
        results = lookup_word(args.word, api_key)
    except urllib.error.HTTPError as error:
        print(f"Ekilex API returned HTTP {error.code}.", file=sys.stderr)
        return 1
    except urllib.error.URLError as error:
        print(f"Could not connect to Ekilex API: {error.reason}", file=sys.stderr)
        return 1
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        print(f"Ekilex API returned invalid JSON: {error}", file=sys.stderr)
        return 1

    if not results:
        print(f"No lemma found for '{args.word}'.")
        return 1

    for result in results:
        print(f"Algvorm: {result['lemma']}")
        definitions = result["definitions"]
        if args.top is not None:
            definitions = definitions[:args.top]
        if definitions:
            for definition in definitions:
                print(f"Seletus: {definition}")
        else:
            print("Eestikeelset seletust ei leitud.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())