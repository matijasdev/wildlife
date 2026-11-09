# Building Wildlife Compare with AI

This project is the AI-collaboration piece in my portfolio. My other projects
are conventionally hand-built; this one is meant to show how I direct, review
and verify AI-assisted implementation.

## My role

I owned the product direction, requirements, prioritisation and review loop.

I did **not** write the application code myself, and I did not independently
debug the code. The implementation, tests, documentation and screenshots were
produced with AI assistance under my direction.

What I did contribute:

- defined the product concept and feature set
- set constraints around architecture, data safety and visual style
- reviewed each iteration in the browser
- identified broken layouts, inconsistent copy, unclear rules and UX problems
- rejected changes that did not fit the product
- requested and reviewed responsive, accessibility and licensing fixes
- ran the test suite and verified the main routes before publishing

## What the AI did

The AI assistant:

- implemented the Flask routes, queries, services and Jinja templates
- wrote the CSS and the small score/points animation scripts
- wrote the unit tests and CI configuration
- repaired image attribution
- generated the README and screenshots

This division is intentional and should be stated plainly in interviews.

## Constraints and guardrails

I gave the assistant explicit constraints rather than open-ended prompts:

- preserve scoring, streak, game-history and progression behaviour unless the
  task specifically required a change
- use SQLAlchemy Core, not an ORM
- keep the existing Flask/Jinja structure
- do not change the database schema without explanation and approval
- preserve the existing visual identity
- keep JavaScript minimal and justified
- keep the species roster and attribution data in sync
- verify routes and tests after changes

## Review loop: examples

The most useful part of the process was not the first output; it was the review
loop.

### 1. Task claiming returned a 400 error

I reported that claiming a daily task returned a 400 error mentioning an
`answer` key. The cause was a task form nested inside the game answer form.
The fix separated the answer form from task claiming and removed the AJAX-only
claim path.

### 2. Notifications were easy to miss

Badge and sticker notifications were originally easy to overlook. I asked for
a bottom-right treatment, then moved badge notices back to the top when the
placement did not fit the page. This was a product/visibility decision, not a
code decision.

### 3. Sticker sources went through several layout revisions

The source panel moved from below the card to the upper-right corner, then to a
vertical column, then to a horizontal card group. Each iteration was driven by
how the result looked in context, not by a preference for a particular CSS
pattern.

### 4. Rules and copy did not match behaviour

I caught cases where the interface described sticker acquisition incorrectly,
where “all species correct” was ambiguous, and where achievement options were
too similar or too grindy. Those became original-data changes and clearer
rules.

### 5. Mobile and accessibility checks

After the desktop UI settled, I checked mobile layouts, added lazy loading for
below-the-fold images, introduced a skip link, visible focus states and a
reduced-motion fallback.

## Verification

The project now has:

- 25 pytest unit tests covering scoring, levels, conservation ranking,
  population formatting, daily helpers, sticker mapping and attribution
- a CI workflow that runs the tests
- screenshot checks at desktop and mobile widths
- route checks for the main pages
- an attribution test that fails when a species image is not credited
- a documented local demo account flow and deployment path

See `README.md` for setup, testing and deployment commands.

## Limitations

- I cannot yet independently maintain or modify the implementation.
- There are no PostgreSQL integration tests; the test suite covers pure logic.
- There is no public hosted demo in this repository yet.
- Accessibility was checked manually, not with an automated audit.

## How to read this project

This is not presented as proof that I hand-wrote the application. It is
evidence that I can:

- turn a broad idea into a constrained, testable product
- direct an AI implementation through multiple review cycles
- notice when output is wrong, inconsistent or visually off
- require verification instead of accepting generated code
- state my contribution honestly

That is the skill this project is meant to demonstrate.
