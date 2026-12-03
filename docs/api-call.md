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
