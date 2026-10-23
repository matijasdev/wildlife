from sqlalchemy import select, func
from sqlalchemy.dialects.postgresql import insert

from app.database import engine
from app.models import species, species_visits


def mark_species_visited(user_id, species_id):

    if not user_id:
        return

    query = (
        insert(species_visits)
        .values(
            user_id=user_id,
            species_id=species_id
        )
        .on_conflict_do_nothing(
            index_elements=["user_id", "species_id"]
        )
    )

    with engine.begin() as connection:
        connection.execute(query)


def get_visited_species_ids(user_id):

    if not user_id:
        return set()

    query = (
        select(species_visits.c.species_id)
        .where(species_visits.c.user_id == user_id)
    )

    with engine.connect() as connection:
        return {
            row.species_id
            for row in connection.execute(query)
        }


def get_visited_species_count(user_id):

    return len(get_visited_species_ids(user_id))



def get_visited_biome_count(user_id):

    if not user_id:
        return 0

    query = (
        select(
            func.count(
                func.distinct(species.c.biome)
            )
        )
        .select_from(
            species_visits.join(
                species,
                species_visits.c.species_id == species.c.id
            )
        )
        .where(species_visits.c.user_id == user_id)
    )

    with engine.connect() as connection:
        return connection.execute(query).scalar() or 0
