from sqlalchemy import (
    insert,
    select,
    func
)

from app.database import engine

from app.models import (
    game_history,
    daily_history,
    species
)

from app.services.scoring import (
    calculate_score,
    calculate_penalty,
    MAX_LOSING_STREAK
)



def create_game_history(
    user_id,
    species_one,
    species_two,
    chosen,
    correct
):

    query = insert(
        game_history
    ).values(
        user_id=user_id,
        species_one=species_one,
        species_two=species_two,
        chosen=chosen,
        correct=correct
    )

    with engine.begin() as connection:
        connection.execute(query)


def get_discovered_species_ids(user_id):

    discovered = set()

    with engine.connect() as connection:

        games = connection.execute(
            select(
                game_history.c.species_one,
                game_history.c.species_two
            )
            .where(
                game_history.c.user_id == user_id
            )
        ).fetchall()

        dailies = connection.execute(
            select(
                daily_history.c.species_one,
                daily_history.c.species_two,
                daily_history.c.chosen
            )
            .where(
                daily_history.c.user_id == user_id
            )
        ).fetchall()

    for row in games:
        for value in (row.species_one, row.species_two):
            if value is not None:
                discovered.add(value)

    for row in dailies:
        for value in (row.species_one, row.species_two, row.chosen):
            if value is not None:
                discovered.add(value)

    return discovered


def get_discovered_species(user_id):

    return len(
        get_discovered_species_ids(user_id)
    )


def get_game_stats(user_id):

    query = (
        select(
            func.count(
                game_history.c.id
            ).label("games"),

            func.coalesce(
                func.sum(game_history.c.correct),
                0
            ).label("correct")
        )
        .where(
            game_history.c.user_id == user_id
        )
    )

    with engine.connect() as connection:
        return connection.execute(query).fetchone()


def get_recent_accuracy(user_id, window):
    """Accuracy percentage over the user's most recent games.

    Only the last ``window`` games are considered, so early mistakes stop
    counting against a player once they improve.
    """

    query = (
        select(
            game_history.c.correct
        )
        .where(
            game_history.c.user_id == user_id
        )
        .order_by(
            game_history.c.created_at.desc(),
            game_history.c.id.desc()
        )
        .limit(
            window
        )
    )

    with engine.connect() as connection:
        results = connection.execute(query).fetchall()

    if not results:
        return 0

    correct = sum(
        1 for result in results
        if result.correct
    )

    return round(correct / len(results) * 100)


def get_losing_streak(user_id):

    query = (
        select(
            game_history.c.correct
        )
        .where(
            game_history.c.user_id == user_id
        )
        .order_by(
            game_history.c.created_at.desc(),
            game_history.c.id.desc()
        )
        .limit(
            MAX_LOSING_STREAK
        )
    )

    with engine.connect() as connection:
        results = connection.execute(query).fetchall()

    streak = 0

    for result in results:

        if result.correct:
            break

        streak += 1

    return streak


def get_comeback_win_count(user_id, minimum_losses=3):

    query = (
        select(game_history.c.correct)
        .where(game_history.c.user_id == user_id)
        .order_by(
            game_history.c.created_at.asc(),
            game_history.c.id.asc()
        )
    )

    with engine.connect() as connection:
        rows = connection.execute(query).fetchall()

    losing_streak = 0
    comebacks = 0

    for row in rows:

        if row.correct:

            if losing_streak >= minimum_losses:
                comebacks += 1

            losing_streak = 0

        else:

            losing_streak += 1

    return comebacks


def has_comeback_win(user_id, minimum_losses=3):

    return get_comeback_win_count(user_id, minimum_losses) > 0


def get_recent_games(
    user_id,
    limit=5
):

    first_species = species.alias("first_species")
    second_species = species.alias("second_species")

    query = (
        select(
            game_history.c.id,
            game_history.c.species_one,
            game_history.c.species_two,
            game_history.c.chosen,
            first_species.c.name.label("first_name"),
            first_species.c.image.label("first_image"),
            second_species.c.name.label("second_name"),
            second_species.c.image.label("second_image"),
            game_history.c.correct,
            game_history.c.created_at
        )
        .select_from(
            game_history
            .join(
                first_species,
                game_history.c.species_one == first_species.c.id
            )
            .join(
                second_species,
                game_history.c.species_two == second_species.c.id
            )
        )
        .where(
            game_history.c.user_id == user_id
        )
        .order_by(
            game_history.c.created_at.asc(),
            game_history.c.id.asc()
        )
    )

    with engine.connect() as connection:
        games = connection.execute(query).fetchall()

    activity = []
    streak = 0
    losing_streak = 0

    for game in games:

        if game.correct:
            streak += 1
            losing_streak = 0
            points = calculate_score(streak)
            correct_species = game.chosen
        else:
            streak = 0
            losing_streak += 1
            points = calculate_penalty(losing_streak)
            correct_species = (
                game.species_two
                if game.chosen == game.species_one
                else game.species_one
            )

        activity.append({
            "id": game.id,
            "species_one": game.species_one,
            "species_two": game.species_two,
            "chosen": game.chosen,
            "correct_species": correct_species,
            "first_name": game.first_name,
            "first_image": game.first_image,
            "second_name": game.second_name,
            "second_image": game.second_image,
            "correct": game.correct,
            "points": points,
            "created_at": game.created_at
        })

    return activity[-limit:][::-1]


def get_game_day_count(user_id):

    query = (
        select(
            func.count(
                func.distinct(
                    func.date(game_history.c.created_at)
                )
            )
        )
        .where(game_history.c.user_id == user_id)
    )

    with engine.connect() as connection:
        return connection.execute(query).scalar() or 0



def get_correct_by_status(user_id):

    query = (
        select(
            species.c.status,
            func.count(game_history.c.id)
        )
        .select_from(
            game_history.join(
                species,
                game_history.c.chosen == species.c.id
            )
        )
        .where(
            game_history.c.user_id == user_id,
            game_history.c.correct == 1
        )
        .group_by(species.c.status)
    )

    with engine.connect() as connection:
        rows = connection.execute(query).fetchall()

    return {
        row.status: row[1]
        for row in rows
    }


def get_correct_comparisons_by_status(user_id):
    """Count correct rounds that featured a species of each status.

    Some statuses (Least Concern) can never be the answer in a
    Higher/Lower round, because the more endangered species always wins.
    This counts correct rounds by the statuses present in the pair
    instead, so answering a Least Concern comparison still registers.
    """

    first_species = species.alias("first_species")
    second_species = species.alias("second_species")

    query = (
        select(
            first_species.c.status.label("first_status"),
            second_species.c.status.label("second_status")
        )
        .select_from(
            game_history
            .join(
                first_species,
                game_history.c.species_one == first_species.c.id
            )
            .join(
                second_species,
                game_history.c.species_two == second_species.c.id
            )
        )
        .where(
            game_history.c.user_id == user_id,
            game_history.c.correct == 1
        )
    )

    with engine.connect() as connection:
        rows = connection.execute(query).fetchall()

    counts = {}

    for row in rows:
        for status in {row.first_status, row.second_status}:
            counts[status] = counts.get(status, 0) + 1

    return counts


def get_game_activity(user_id, start, end):
    """Return ``(correct,)`` rows for games played within a time range."""

    query = (
        select(game_history.c.correct)
        .where(
            game_history.c.user_id == user_id,
            game_history.c.created_at >= start,
            game_history.c.created_at < end
        )
        .order_by(
            game_history.c.created_at.asc(),
            game_history.c.id.asc()
        )
    )

    with engine.connect() as connection:
        return connection.execute(query).fetchall()


def get_accuracy_by_biome(user_id):
    """Answers and correct answers, grouped by chosen species' biome."""

    query = (
        select(
            species.c.biome,
            func.count(game_history.c.id).label("answers"),
            func.coalesce(
                func.sum(game_history.c.correct),
                0
            ).label("correct")
        )
        .select_from(
            game_history.join(
                species,
                game_history.c.chosen == species.c.id
            )
        )
        .where(
            game_history.c.user_id == user_id
        )
        .group_by(
            species.c.biome
        )
    )

    with engine.connect() as connection:
        rows = connection.execute(query).fetchall()

    return {
        row.biome: {
            "answers": row.answers,
            "correct": row.correct
        }
        for row in rows
    }
