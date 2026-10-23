import random

from sqlalchemy import select

from app.database import engine
from app.models import species, species_locations



def get_random_species_pair():

    query = select(species)


    with engine.connect() as connection:

        animals = connection.execute(query).fetchall()


    if len(animals) < 2:
        raise Exception(
            "Not enough species in database"
        )

    while True:

        first, second = random.sample(
            animals,
            2
        )

        if first.status != second.status:
            return first, second



def get_species_by_id(species_id):

    query = (
        select(species)
        .where(
            species.c.id == species_id
        )
    )


    with engine.connect() as connection:

        return connection.execute(query).fetchone()


def get_all_species():

    query = select(species)


    with engine.connect() as connection:

        return connection.execute(
            query
        ).fetchall()


def get_species_locations(species_id):

    query = (
        select(species_locations)
        .where(
            species_locations.c.species_id == species_id
        )
        .order_by(
            species_locations.c.id
        )
    )


    with engine.connect() as connection:

        return connection.execute(query).fetchall()