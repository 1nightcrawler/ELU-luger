# Getting started

This guide sets up the Flask prototype for local development. Commands assume the repository root is the current directory unless noted. The checked-in migration repository is at the root. The root `.flaskenv` file configures Flask to load `run.py` and use the development configuration.

## Prerequisites

- Git
- Python 3.11 (the current development environment uses Python 3.11.5)
- PowerShell on Windows, or a POSIX-compatible shell on macOS/Linux
- Node.js and npm for building frontend assets (Tailwind CSS and Lucide icons)

Use a virtual environment so project packages do not change your system Python.

## Clone the repository

```shell
git clone <repository-url>
cd ELU-luger
```

Replace `<repository-url>` with the repository URL provided by the project team.

## Create and install the environment

### Windows PowerShell

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell prevents activation, run the environment's Python directly instead:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### macOS/Linux

```shell
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The `myenv/` environment used by one developer is local to that machine. Create your own `.venv/`; do not copy or commit a virtual environment.

## Secrets (`.env`)

Some features need keys that must not be committed. Put them in a file named
`.env` in the repository root; it is ignored by Git:

```text
EKILEX_API_KEY=your-api-key
```

`flask run` loads `.env` automatically (python-dotenv), and so do the scripts
in `scripts/`. Restart `flask run` after changing it. A variable already set
in your shell takes precedence over `.env`. Without the key, everything works
except word lookup. Ask the team for the key privately.

## Initialize or update the local database

The repository already contains a Flask-Migrate repository in `migrations/` and an initial schema revision. For a fresh clone, apply the committed migrations:

```shell
flask db upgrade
flask db current
```

Run these from the repository root with the virtual environment active. Flask reads `FLASK_APP=run.py` from `.flaskenv`. Do **not** run `db init` for the normal setup: that command creates a new migration repository, and this project already has one. The development configuration uses `DEV_DATABASE_URL` when it is set; otherwise it uses the SQLite file `data-dev.sqlite` at the repository root. The test configuration similarly accepts `TEST_DATABASE_URL` and otherwise uses `data-test.sqlite` at the repository root.

The database file is local state and is ignored by Git. Keep important local data backed up separately; migrations reproduce the schema, not the contents of a developer's database. A fresh database is empty. `flask seed` adds one example book, and `flask import-book` imports a `.txt` book (see the README); there is no seed data for users, classrooms or assessments yet.

For more detail about tables, relationships, and current limitations, see [Database model](database.md).

## Run the web application

From the repository root, with the virtual environment active, start the development server:

```shell
flask run
```

The installed `python-dotenv` package lets Flask CLI load `.flaskenv` automatically. That file points Flask to `run.py`, enables debug mode, and selects the development configuration, so you do not need to pass `--app` or `--debug` manually. Open <http://127.0.0.1:5000/> in your browser. The current application is an early prototype; the active route renders the landing page, while much of the database model describes functionality that does not yet have complete application routes or workflows.

Stop the development server with `Ctrl+C`.

Before the first run, build the frontend assets once (see the next two
sections): `npm install`, `npx vite build` (icons) and the Tailwind build.
Without them the pages load unstyled and without icons.

## Adding icons

The project uses Lucide icons in its Jinja templates. Icon names used in templates must be registered in [`frontend/main.js`](../frontend/main.js), which imports the required icons and calls `createIcons`. For example, import `Book` to use `data-lucide="book"`, or `ChartColumn` to use `data-lucide="chart-column"`. Add every icon used by a template to the `icons` object passed to `createIcons`.

Install the JavaScript dependencies from the repository root if they are not installed yet:

```shell
npm install
```

After changing the imports or registered icons, build the browser bundle:

```shell
npx vite build
```

The Vite configuration writes the bundle to `app/static/dist/app.js`; [`base.html`](../app/templates/base.html) loads it for the templates. Refresh the page after rebuilding. If an icon remains empty, check that the `data-lucide` name matches an icon registered in `frontend/main.js`.

## Build Tailwind CSS

From the repository root, run the Tailwind watcher:

```shell
npm run tailwind-build
```

The script in [`package.json`](../package.json) watches the templates and CSS sources configured in [`tailwind.config.js`](../tailwind.config.js), and writes the generated stylesheet to `app/static/dist/tailwind.css`. Keep this command running during development so changes to Tailwind classes are included in the CSS. The base template loads that generated stylesheet.

## Run the tests

With the virtual environment active and the repository root as the current directory, run the test suite through the Flask CLI:

```shell
flask test
```

This project uses Python's built-in `unittest` framework; the `test` command discovers and runs tests in `tests/`. The tests use the testing configuration (`TESTING=True`) and create/drop their tables during each test. By default, this configuration uses `data-test.sqlite` at the repository root; set `TEST_DATABASE_URL` to use a different test database. Do not point it at a development or production database.

## Change the database schema

When a model change alters the schema, generate a migration, inspect it, then apply it:

```shell
flask db migrate -m "describe the schema change"
# Review the new file under migrations/versions/ before applying it.
flask db upgrade
```

Commit both the model change and the generated migration. Autogeneration is a draft: check that it includes the intended columns, constraints, indexes, and foreign keys. Do not edit the database manually or use `db.create_all()` as a replacement for migrations.

Only run this once if creating a brand-new migration repository (not needed for the normal clone workflow):

```shell
flask db init
```

If a migration or upgrade fails, stop and inspect the error and generated revision before trying another migration. Do not delete the local SQLite database as a generic fix; that destroys its data.

## Working with branches

Switching Git branches changes the checked-out code and migration files, but it does **not** change the local database. By default, branches use the same `data-dev.sqlite` development database (unless `DEV_DATABASE_URL` is set).

Before switching, save or stash your code changes. If you applied migrations that are not present on the branch you are switching to, downgrade the database while still on the branch that contains those migration files:

```shell
flask db current
flask db history
flask db downgrade <shared-revision>
```

Replace `<shared-revision>` with the latest migration revision that exists on both branches (the common point in their migration history). Back up any data you need first: a downgrade runs the migration's `downgrade()` function and may drop tables or data.

Then switch branches and apply that branch's migrations:

```shell
git switch <target-branch>
flask db upgrade
flask db current
```

If you already switched away, return to the branch containing the applied migrations, downgrade to the shared revision, then switch back. Do not use `flask db stamp` as a substitute for downgrading: it changes Alembic's recorded revision without changing the database schema. If you frequently move between branches with different schemas, use a separate development database for each branch by setting `DEV_DATABASE_URL` accordingly.

## Project layout

```text
run.py               Flask CLI entry point and test command
config.py            development, testing, and production settings
.flaskenv             local Flask CLI configuration
app/
  __init__.py         application factory and SQLAlchemy extension
  models.py           SQLAlchemy models and enums
  api/                API blueprint
  main/               main web blueprint and views
  templates/          Jinja templates
  ekilex.py           Ekilex word lookup and offline cache
migrations/
  versions/           committed Alembic/Flask-Migrate revisions
frontend/
  main.js             icon bundle entry point (Vite)
scripts/
  build_word_cache.py pre-fetch word lookups for offline use
  ekilex.py           look up a word from the command line
content/demo/         demo text and cover
hardware/             Arduino firmware, Pi setup, schematic
tests/                unittest tests (python) and node tests (.mjs)
docs/
  getting-started.md  this guide
  database.md         data model reference
  api-call.md         Ekilex word lookup
requirements.txt      Python dependencies
.env                  local secrets (not in Git)
```

## Troubleshooting

- **Flask cannot find the app or a CLI command:** make sure the virtual environment is active, dependencies are installed, and the current directory is the repository root so Flask can load `.flaskenv`.
- **Import or migration errors:** review the full traceback and verify that models import successfully before generating migrations. Do not apply a partial or hand-edited schema as a workaround.
- **Database and model differ:** run `flask db current` and inspect the revisions under `migrations/versions/`. Create and review a migration for model changes, then run `flask db upgrade`.
