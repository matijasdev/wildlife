from sqlalchemy import select

from app.database import engine
from app.models import badges



def get_user_badges(user_id):

    query = (
        select(badges)
        .where(
            badges.c.user_id == user_id
        )
    )


    with engine.connect() as connection:

        return connection.execute(
            query
        ).fetchall()