# Current API call(s)

## Lookup an Ekilex lemma and definition

Environment must first be properly installed!

Create a `.env` file in the repository root and add your Ekilex API key:

```text
EKILEX_API_KEY=your-api-key
```

With the virtual environment active and the repository root as the current directory, look up a word or inflected form:

```powershell
python scripts/ekilex.py läks
```

The command prints each matching lemma and its definitions. Add `--top 3` to show only the first three definitions:

```powershell
python scripts/ekilex.py läks --top 3
```

Also works with other amounts as well, such as '--top 1' or '--top 2'.
Without `--top`, all definitions are shown. Keep the key private; `.env` is excluded from Git.

## In the app

The reader calls `GET /api/word-lookup?word=<word>` when a word is held down.
It returns up to three definitions per lemma:

```json
{"results": [{"lemma": "hunt", "definitions": ["..."]}]}
```

Without `EKILEX_API_KEY` the endpoint answers 503; if Ekilex can't be reached,
502. A lookup takes a few seconds, because Ekilex is queried once for the word
and once more for every matching word form.

## Offline cache

To make lookups instant and independent of internet (e.g. for a demo),
pre-fetch every word of a text once:

```shell
python scripts/build_word_cache.py content/demo/libahunt-act1.txt
```

This writes `content/demo/word_cache.json` (not committed). The endpoint checks
this file first and only calls Ekilex for words that are not in it; those
results are also kept in memory until the app restarts. Restart the app after
building the cache. Running the script again only fetches missing words.
