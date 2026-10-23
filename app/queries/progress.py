from sqlalchemy import (
    select,
    insert,
    update
)

from app.database import engine

from app.models import user_progress



def create_progress(user_id):

    query = insert(
        user_progress
    ).values(
        user_id=user_id,
        score=0,
        current_streak=0,
        best_streak=0
    )


    with engine.begin() as connection:

        connection.execute(query)




def get_progress(user_id):

    query = (
        select(user_progress)
        .where(
            user_progress.c.user_id == user_id
        )
    )


    with engine.connect() as connection:

        return connection.execute(query).fetchone()



def update_progress(
    user_id,
    score,
    streak
):

    current = get_progress(user_id)


    best = max(
        current.best_streak,
        streak
    )


    query = (
        update(user_progress)
        .where(
            user_progress.c.user_id == user_id
        )
        .values(
            score=score,
            current_streak=streak,
            best_streak=best
        )
    )


    with engine.begin() as connection:

        connection.execute(query)