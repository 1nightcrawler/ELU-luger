"""Pre-fetch Ekilex lookups for every word in a text, so the word popup works offline.

Usage (repository root, venv active, EKILEX_API_KEY in .env):
    python scripts/build_word_cache.py content/demo/libahunt-act1.txt

Writes content/demo/word_cache.json. Running it again only fetches words that
are not cached yet. Restart the app afterwards so it reads the new file.
"""
import argparse
import json
import os
import sys
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.ekilex import CACHE_PATH, lookup_word, words_in_text


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("text_file", help="UTF-8 text whose words to pre-fetch")
    parser.add_argument("--workers", type=int, default=6, help="parallel requests (default 6)")
    args = parser.parse_args()

    api_key = os.getenv("EKILEX_API_KEY")
    if not api_key:
        sys.exit("EKILEX_API_KEY is not set (put it in .env).")

    cache = {}
    if CACHE_PATH.is_file():
        cache = json.loads(CACHE_PATH.read_text(encoding="utf-8"))

    text = Path(args.text_file).read_text(encoding="utf-8")
    todo = [word for word in words_in_text(text) if word not in cache]
    print(f"{len(cache)} words already cached, fetching {len(todo)}...")

    failed = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(lookup_word, word, api_key): word for word in todo}
        for done, future in enumerate(as_completed(futures), 1):
            word = futures[future]
            try:
                cache[word] = future.result()
            except (urllib.error.URLError, json.JSONDecodeError, UnicodeDecodeError) as error:
                failed.append(word)
                print(f"  failed: {word} ({error})")
            if done % 50 == 0:
                print(f"  {done}/{len(todo)}")

    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"Saved {len(cache)} words to {CACHE_PATH}.")
    if failed:
        print(f"{len(failed)} words failed; run the script again to retry them.")


if __name__ == "__main__":
    main()
