# Lugemisseade

A prototype device that supports the development of functional reading
skills for students with special educational needs. Students read texts
matched to their level and answer reading comprehension questions;
teachers can follow their progress.

A Tallinn University ELU project.

## Text import

Books are stored in the database. Import a plain-text book with:

    flask import-book path/to/book.txt --author "Author Name"

The first line of the file is the title; paragraphs are separated by blank lines. Files can be UTF-8 or Windows-1257 (older Estonian text files). A book with the same title and author is not imported twice.

Only `.txt` is supported for now; `.docx` and `.epub` are planned. PDF is not supported.

## Word lookup

Holding a word on the reading page shows its base form and definitions from
[Ekilex](https://ekilex.ee) (EKI's dictionary API). It needs an API key in
`.env` (`EKILEX_API_KEY=...`, never committed) and internet. Words of the demo
text can be pre-fetched for offline use; see [Word lookup](docs/api-call.md).

## Technologies

Python + Flask (backend), HTML/CSS/JS (frontend), SQLite (database).
Target hardware: Raspberry Pi 400 with a touchscreen.

## Documentation

- [Setting up and running the development environment](docs/getting-started.md)
- [Database model](docs/database.md)
- [Word lookup (Ekilex)](docs/api-call.md)
- [Raspberry Pi setup](hardware/pi/README.md)
- [Input buttons and encoder: key map](hardware/keymap.md); wiring schematic in `hardware/schematic/`

Instructions for running the app, migrations and the development workflow are in the getting-started guide.

## Project structure

- `app/` – Flask application, models and templates
- `migrations/` – database migrations
- `docs/` – development and database documentation
- `frontend/` – JavaScript bundled by Vite (icons)
- `scripts/` – helper scripts (Ekilex lookup, word cache)
- `content/demo/` – demo text (Libahunt, act one) and its cover
- `content/texts/` – planned location for reading texts
- `hardware/input/` – Arduino firmware for the buttons and encoder (PlatformIO)
- `hardware/pi/` – Raspberry Pi kiosk setup
- `hardware/schematic/` – KiCad wiring schematic (+ PDF)

## Development workflow

These are not a hard requirement, but just good practice to keep things clean.

- `main` must always work: the app starts and migrations apply.
- Every change is made on its own short-lived branch and merged into `main` through a pull request (PR).
- Branch names follow the commit prefixes: `feat/…`, `fix/…`, `docs/…`, `chore/…`, `refactor/…` (e.g. `feat/txt-import`).
- Documentation for a feature goes on the same branch as its code. Small documentation fixes (e.g. typos) may go directly to `main`; code changes never do.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/): imperative mood, subject line of at most 50 characters, e.g. `feat: add TXT import script`.
- Only one branch at a time changes the database schema (`app/models.py`). Tell the group, and merge the branch before anyone else changes the schema. Otherwise Alembic ends up with two heads and `db upgrade` fails.
- Before merging, check that the app starts and that `db upgrade` works on an empty database.
- Never commit database files, virtual environments or student voice recordings (see `.gitignore`).
