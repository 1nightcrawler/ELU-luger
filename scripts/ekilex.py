import argparse
import json
import os
import sys
from pathlib import Path
import urllib.error

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.ekilex import lookup_word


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