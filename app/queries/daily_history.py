from sqlalchemy import (
    select,
    insert,
    func
)

from app.database import engine

from app.models import daily_history


def get_daily_history(
    user_id,
    daily_number
):

    query = (
        select(daily_history)
        .where(
            (daily_history.c.user_id == user_id)
            &
            (daily_history.c.daily_number == daily_number)
        )
    )

    with engine.connect() as connection:
        return connection.execute(query).fetchone()


def create_daily_history(
    user_id,
    daily_number,
    species_one,
    species_two,
    chosen,
    correct
):

    query = insert(daily_history).values(
        user_id=user_id,
        daily_number=daily_number,
        species_one=species_one,
        species_two=species_two,
        chosen=chosen,
        correct=correct
    )

    with engine.begin() as connection:
        connection.execute(query)


def get_daily_history_range(
    user_id,
    start_number,
    end_number
):

    query = (
        select(
            daily_history.c.daily_number,
            daily_history.c.correct
        )
        .where(
            (daily_history.c.user_id == user_id)
            &
            (daily_history.c.daily_number >= start_number)
            &
            (daily_history.c.daily_number <= end_number)
        )
    )

    with engine.connect() as connection:
        return connection.execute(query).fetchall()


def get_daily_numbers(user_id):

    query = (
        select(daily_history.c.daily_number)
        .where(
            (daily_history.c.user_id == user_id)
            &
            (daily_history.c.correct == 1)
        )
        .order_by(
            daily_history.c.daily_number.desc()
        )
    )

    with engine.connect() as connection:
        return connection.execute(query).fetchall()


def get_daily_attempt_numbers(user_id):

    query = (
        select(daily_history.c.daily_number)
        .where(daily_history.c.user_id == user_id)
        .order_by(
            daily_history.c.daily_number.desc()
        )
    )

    with engine.connect() as connection:
        return connection.execute(query).fetchall()



def get_earliest_daily_number(user_id):

    query = (
        select(func.min(daily_history.c.daily_number))
        .where(daily_history.c.user_id == user_id)
    )

    with engine.connect() as connection:
        return connection.execute(query).scalar()


def get_daily_results(user_id):

    query = (
        select(
            daily_history.c.daily_number,
            daily_history.c.correct
        )
        .where(daily_history.c.user_id == user_id)
        .order_by(daily_history.c.daily_number.asc())
    )

    with engine.connect() as connection:
        return connection.execute(query).fetchall()
