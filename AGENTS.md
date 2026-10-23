# Wildlife Game project instructions

## Project
- This is a portfolio project demonstrating practical, understandable software development and responsible AI-assisted development.
- It is an educational Higher/Lower-style conservation game.
- The game compares two species and asks which one is more endangered.
- Species use five IUCN statuses, ranked from least to most threatened: LC (Least Concern), NT (Near Threatened), VU (Vulnerable), EN (Endangered), CR (Critically Endangered).
- Pairs always have different statuses, so an LC species can never be the correct answer — the more threatened species always wins. LC should therefore be rewarded through comparison-based metrics, not "answered LC correctly".
- `seed.py` is the source of truth for the species roster. Update it alongside any database change.
- Preserve the existing scoring, streak, game-history, and progression behavior unless the task specifically changes it.
- Do not invent game mechanics, UI behavior, database fields, or requirements. If something is unclear and affects the implementation, ask or clearly state the assumption.

## Stack and architecture
- Flask
- PostgreSQL
- SQLAlchemy Core
- Jinja templates
- Custom CSS in `app/static/css/style.css` (no Bootstrap or other UI framework)
- Python
- pytest when automated tests provide meaningful value
- Use SQLAlchemy Core for all database access; do not introduce an ORM.
- Keep the existing simple project structure and straightforward Flask routes, queries, and service functions.
- Keep business logic out of templates when practical.
- Reuse existing helpers, queries, and patterns rather than duplicating them.
- Do not introduce new abstractions, files, or architectural patterns unless they provide a clear benefit to the requested task.

## Frontend
- No JavaScript by default. Prefer server-side Flask/Jinja solutions.
- Use JavaScript only when genuinely necessary or when its benefits clearly outweigh the added complexity.
- Follow the existing CSS conventions; no new frontend dependencies.
- Preserve the existing visual style unless the task specifically concerns the design.

## Portfolio standards
- Code should be clear, maintainable, and understandable enough for me to explain and defend in an interview.
- Do not add complexity, abstractions, comments, documentation, or features merely to make the project appear more sophisticated.
- When an important technical decision is made, briefly explain the reasoning and relevant tradeoffs.

## Data and licensing
- Image and text sources require attribution. `data/attribution.json` holds the per-image author and licence, surfaced on `/credits`.
- Keep `data/attribution.json` in sync when species or images are added or removed.

## Project safety
- Do not change the database schema or make migrations without explaining the reason and expected impact and asking first.
- Do not destroy existing database data.
- Never commit or push changes unless explicitly asked.
