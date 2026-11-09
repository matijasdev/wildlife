# Wildlife Compare

Wildlife Compare is an educational Higher/Lower game about endangered species.
Players compare two animals, choose the more threatened one, and build a field
journal of species, achievements, badges and biome progress as they play.

The project is built as a server-rendered Flask application with PostgreSQL,
SQLAlchemy Core and custom CSS.


## About this project and AI use

This is the **AI-collaboration project** in my portfolio. My other projects
are conventionally hand-built. Here, I owned the product direction, constraints
and review loop; the implementation, tests and documentation were produced with
AI assistance under my direction.

I did not write the application code myself. See
[docs/ai-collaboration.md](docs/ai-collaboration.md) for an honest account of
the division of labour, the review process, verification and current
limitations.

## Screenshots

| Home | Game |
| --- | --- |
| ![Home page](docs/screenshots/home.jpg) | ![Game page](docs/screenshots/game.jpg) |

| Profile | Field journal |
| --- | --- |
| ![Profile page](docs/screenshots/profile.jpg) | ![Field journal](docs/screenshots/journal.jpg) |

## Try the demo

Run the app locally and use **Try Demo** on the home page. It creates a private
guest account for that browser session, so you can try the game without
registering. There is no shared demo account and no public hosted demo linked
from this repository.

## Features

- Higher/Lower comparisons using five IUCN statuses: LC, NT, VU, EN and CR.
- Daily challenge with a monthly calendar, attempt history and streak rewards.
- Species encyclopedia with conservation status, habitat, range and key facts.
- Discovery and field-journal system: collect stickers through achievements
  and completed biomes.
- Achievement, badge and cosmetic progression:
  - levels and XP
  - avatar and border rewards
  - achievement and biome sticker sources
- Daily and weekly tasks, with server-side claiming and automatic settlement.
- Guest accounts through the **Try Demo** flow.
- Responsive custom UI, dark theme and accessible focus/reduced-motion support.
- Credits page generated from `data/attribution.json`.

## Tech stack

- **Flask** for routing, sessions and Jinja templates
- **PostgreSQL** for application data
- **SQLAlchemy Core** for database access (no ORM)
- **Flask-WTF / CSRFProtect** for CSRF protection
- **Custom CSS** in `app/static/css/style.css`
- **pytest** for unit tests
- **Gunicorn** for production serving
- **Docker / docker-compose** for a repeatable local deployment

JavaScript is intentionally minimal. It is used only for the numeric
score/points animations on the game and result pages. Task claiming, calendar
navigation and the rest of the UI work through normal server-side requests.

## Project structure

```text
app/
  __init__.py          app factory, request hooks, nav context
  database.py          SQLAlchemy engine and schema compatibility helpers
  models.py            SQLAlchemy Core tables
  queries/             database queries
  routes/              Flask blueprints
  services/            scoring, levels, rewards, achievements, stickers, tasks
  templates/           Jinja templates
  static/css/          custom CSS
data/
  attribution.json     image credits and licences
tests/                 unit tests
seed.py                source of truth for the species roster
```

## Local setup

Requirements: Python 3.12+ and PostgreSQL.

```bash
git clone <repository-url>
cd wildlife

python -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
```

Copy `.env.example` to `.env` and set:

```env
DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/wildlife_compare
SECRET_KEY=replace-with-a-long-random-value
IUCN_API_KEY=
```

Then create the schema and seed the species data:

```bash
python seed.py
```

Seed data is safe to re-run: existing species ids and game history are kept,
while missing species and locations are added and changed details are updated.

Start the development server:

```bash
python main.py
```

The app runs at <http://127.0.0.1:5000>.

## Docker

```bash
docker compose up --build
```

The app is served at <http://127.0.0.1:8000>. The compose file starts PostgreSQL
with a health check and supplies the app's database URL. Seed the built
container once:

```bash
docker compose exec app python seed.py
```

Replace the example `SECRET_KEY` before using the container outside local
development.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The test suite covers scoring, level boundaries, conservation ranking,
population formatting, daily streaks/calendar helpers, achievement-to-sticker
mapping and image attribution coverage. The tests are unit-level and do not
require a running database. CI runs the same command through
`.github/workflows/tests.yml`.

## Data and licensing

Species status and conservation information are based on IUCN Red List
assessments and curated educational summaries. Images come from Wikimedia
Commons and other credited sources.

Per-image authors and licences are stored in `data/attribution.json` and
displayed at `/credits`. Keep that file in sync when adding or removing a
species or image.

`seed.py` is the source of truth for the species roster.

## Design notes and tradeoffs

- **Server-rendered first:** most interactions are normal links and forms so
  the core game works without client-side state.
- **No ORM:** SQLAlchemy Core keeps the SQL and schema explicit and matches the
  project's teaching/portfolio goals.
- **Derived progression:** task progress, biome progress and most achievements
  are calculated from game/daily history instead of duplicated counters.
- **Stable sticker rules:** achievement-to-sticker mapping is deterministic and
  excludes ultra-grind achievements from the sticker pool.
- **Progressive enhancement:** the small score animations read server-rendered
  values and fall back to the final values if JavaScript is unavailable.

## Known limitations

- Achievement and biome completion are calculated on request rather than by a
  background worker.
- Daily task settlement is triggered on the next authenticated request.
- The project currently ships with seed data and a local demo flow, not a
  public hosted deployment.
