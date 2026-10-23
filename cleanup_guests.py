"""Remove abandoned guest accounts.

The "Try Demo" button on the home page creates a private guest account for
each browser session. Nothing removes them, so they accumulate over time.

By default this only reports what it would delete. Guests are eligible when
they are older than ``--days`` and have never played a game or daily
challenge, so no real progress is ever discarded.

    python cleanup_guests.py
    python cleanup_guests.py --days 14 --delete
"""

import argparse
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select, union

from app.database import engine
from app.models import daily_history, game_history, users


def find_abandoned_guests(days):
    """Guest accounts older than ``days`` with no recorded activity."""

    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)

    played = union(
        select(game_history.c.user_id),
        select(daily_history.c.user_id)
    )

    query = (
        select(
            users.c.id,
            users.c.username,
            users.c.created_at
        )
        .where(
            users.c.is_guest == 1,
            users.c.created_at < cutoff,
            users.c.id.not_in(played)
        )
        .order_by(users.c.id)
    )

    with engine.connect() as connection:
        return connection.execute(query).fetchall()


def delete_guests(user_ids):

    with engine.begin() as connection:

        connection.execute(
            delete(users).where(users.c.id.in_(user_ids))
        )


def main():

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--days",
        type=int,
        default=7,
        help="minimum age in days (default: 7)"
    )
    parser.add_argument(
        "--delete",
        action="store_true",
        help="actually delete the accounts (default: dry run)"
    )
    args = parser.parse_args()

    guests = find_abandoned_guests(args.days)

    if not guests:
        print(f"No abandoned guests older than {args.days} days.")
        return

    print(f"{len(guests)} abandoned guest(s) older than {args.days} days:")

    for guest in guests[:20]:
        print(f"  id={guest.id} {guest.username} created={guest.created_at:%Y-%m-%d}")

    if len(guests) > 20:
        print(f"  ... and {len(guests) - 20} more")

    if not args.delete:
        print("\nDry run. Re-run with --delete to remove them.")
        return

    delete_guests([guest.id for guest in guests])
    print(f"\nDeleted {len(guests)} guest account(s).")


if __name__ == "__main__":
    main()
