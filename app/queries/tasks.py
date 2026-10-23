from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.database import engine
from app.models import task_claims


def get_claimed_keys(user_id, period):

    query = (
        select(task_claims.c.task_key)
        .where(
            (task_claims.c.user_id == user_id)
            &
            (task_claims.c.period == period)
        )
    )

    with engine.connect() as connection:
        return {
            row.task_key
            for row in connection.execute(query)
        }


def record_claim(user_id, task_key, period):
    """Claim a task reward exactly once. Returns True if newly claimed."""

    query = (
        insert(task_claims)
        .values(
            user_id=user_id,
            task_key=task_key,
            period=period
        )
        .on_conflict_do_nothing(
            index_elements=["user_id", "task_key", "period"]
        )
        .returning(task_claims.c.id)
    )

    with engine.begin() as connection:
        return connection.execute(query).fetchone() is not None


def record_claims(user_id, task_keys, period):
    """Record multiple one-off claim keys in a single transaction."""

    if not task_keys:
        return

    query = (
        insert(task_claims)
        .values([
            {
                "user_id": user_id,
                "task_key": task_key,
                "period": period
            }
            for task_key in task_keys
        ])
        .on_conflict_do_nothing(
            index_elements=["user_id", "task_key", "period"]
        )
    )

    with engine.begin() as connection:
        connection.execute(query)
