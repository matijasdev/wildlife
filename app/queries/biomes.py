from sqlalchemy import (
    select,
    insert,
    func,
    union
)

from app.database import engine

from app.models import (
    biome_progress,
    species,
    game_history
)


BIOMES = [
    "Forest",
    "Ocean",
    "Desert",
    "Grassland",
    "Freshwater",
    "Mountains",
    "Coastal"
]


def create_biomes(user_id):
    """Give a user a progress row for every biome.

    Safe to call more than once: rows that already exist are skipped, so
    new biomes added to the game appear for existing users too.
    """

    with engine.begin() as connection:

        existing = {
            row[0]
            for row in connection.execute(
                select(biome_progress.c.biome)
                .where(biome_progress.c.user_id == user_id)
            )
        }

        for biome in BIOMES:

            if biome in existing:

                continue

            connection.execute(
                insert(biome_progress)
                .values(
                    user_id=user_id,
                    biome=biome,
                    completed=0,
                    total=0
                )
            )



def get_biomes(user_id):

    create_biomes(user_id)

    # A biome counts a species when it appears in a correctly answered
    # round, whether it was the chosen card or the other option.
    correct_species = union(
        select(
            game_history.c.species_one.label("species_id")
        ).where(
            game_history.c.user_id == user_id,
            game_history.c.correct == 1,
            game_history.c.species_one.is_not(None)
        ),
        select(
            game_history.c.species_two.label("species_id")
        ).where(
            game_history.c.user_id == user_id,
            game_history.c.correct == 1,
            game_history.c.species_two.is_not(None)
        )
    ).subquery()

    completed_species = (
        select(
            func.count(func.distinct(correct_species.c.species_id))
        )
        .select_from(
            correct_species.join(
                species,
                species.c.id == correct_species.c.species_id
            )
        )
        .where(
            species.c.biome == biome_progress.c.biome
        )
        .scalar_subquery()
    )

    total_species = (
        select(func.count(species.c.id))
        .where(
            species.c.biome == biome_progress.c.biome
        )
        .scalar_subquery()
    )

    query = (
        select(
            biome_progress.c.biome,
            completed_species.label("completed"),
            total_species.label("total")
        )
        .where(
            biome_progress.c.user_id == user_id
        )
        .order_by(
            biome_progress.c.biome
        )
    )

    with engine.connect() as connection:

        return connection.execute(
            query
        ).fetchall()
