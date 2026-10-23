from sqlalchemy import (
    select,
    insert,
    update
)

from app.database import engine

from app.models import users



def get_user_by_username(username):

    query = (
        select(users)
        .where(
            users.c.username == username
        )
    )


    with engine.connect() as connection:

        return connection.execute(
            query
        ).fetchone()



def get_user_by_id(user_id):

    query = (
        select(users)
        .where(
            users.c.id == user_id
        )
    )


    with engine.connect() as connection:

        return connection.execute(
            query
        ).fetchone()



def create_user(
    username,
    password_hash,
    is_guest=0
):

    query = insert(users).values(
        username=username,
        password_hash=password_hash,
        is_guest=is_guest
    )


    with engine.begin() as connection:

        result = connection.execute(query)

        return result.inserted_primary_key[0]


def set_user_cosmetics(
    user_id,
    avatar=None,
    border=None
):
    """Update only the cosmetics provided (``None`` leaves them unchanged)."""

    values = {}

    if avatar is not None:
        values["avatar"] = avatar

    if border is not None:
        values["border"] = border

    if not values:
        return

    query = (
        update(users)
        .where(users.c.id == user_id)
        .values(**values)
    )

    with engine.begin() as connection:
        connection.execute(query)