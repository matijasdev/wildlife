from flask import (
    Blueprint,
    redirect,
    render_template,
    request,
    session
)

from app.queries.species import (
    get_random_species_pair,
    get_species_by_id
)

from app.services.game_logic import (
    get_more_endangered
)

from app.queries.progress import (
    update_progress,
    get_progress
)

from app.queries.game_history import (
    create_game_history,
    get_discovered_species_ids,
    get_losing_streak
)

from app.services.badges import check_badges, get_badge_details
from app.services.levels import get_level_info
from app.services.rewards import get_level_unlocks
from app.services.scoring import (
    calculate_score,
    calculate_streak_points,
    calculate_penalty
)
from app.services.auth_guard import login_required
from app.services.stickers import get_collected_species_ids
from app.services.tasks import get_task_board


game = Blueprint(
    "game",
    __name__
)


@game.route("/game")
@login_required
def play():

    first = None
    second = None

    first_id = session.get("species_one")
    second_id = session.get("species_two")

    if first_id and second_id:

        first = get_species_by_id(first_id)
        second = get_species_by_id(second_id)

    if not first or not second or first.id == second.id:

        first, second = get_random_species_pair()

    session["species_one"] = first.id
    session["species_two"] = second.id

    progress = get_progress(session["user_id"])

    discovered = get_discovered_species_ids(session["user_id"])

    streak_points = calculate_streak_points(progress.current_streak)

    streak_scale = round(1 + min(streak_points / 250, 0.45), 2)

    streak_points_before = session.pop(
        "streak_points_before",
        streak_points
    )

    streak_points_gained = session.pop(
        "streak_points_gained",
        0
    )

    score_before = session.pop(
        "score_before",
        progress.score
    )

    score_change = session.pop(
        "score_change",
        0
    )

    if streak_points_gained <= 0:

        streak_points_before = streak_points
        streak_points_gained = 0

    suppress_new_species = session.pop("suppress_new_species", False)

    return render_template(
        "game.html",
        first=first,
        second=second,
        first_new=first.id not in discovered and not suppress_new_species,
        second_new=second.id not in discovered and not suppress_new_species,
        score=progress.score,
        streak=progress.current_streak,
        streak_points=streak_points,
        streak_points_before=streak_points_before,
        streak_points_gained=streak_points_gained,
        score_before=score_before,
        score_change=score_change,
        streak_scale=streak_scale,
        tasks=get_task_board(session["user_id"]),
        task_flash=session.pop("task_flash", None)
    )


@game.route("/result")
@login_required
def result():

    data = session.get("game_result")

    if not data:
        return redirect("/game")

    first = get_species_by_id(data["first_id"])
    second = get_species_by_id(data["second_id"])
    chosen = get_species_by_id(data["chosen_id"])
    correct = get_species_by_id(data["correct_id"])

    if not first or not second or not chosen or not correct:
        session.pop("game_result", None)
        return redirect("/game")

    new_stickers = [
        animal
        for animal in (
            get_species_by_id(animal_id)
            for animal_id in data.get("new_sticker_ids", [])
        )
        if animal
    ]

    if data.get("new_sticker_ids"):
        session["game_result"] = {
            **data,
            "new_sticker_ids": []
        }

    return render_template(
        "result.html",
        first=first,
        second=second,
        chosen=chosen,
        correct=correct,
        correct_answer=data["correct_answer"],
        new_stickers=new_stickers,
        score=data["score"],
        streak=data["streak"],
        points=data["points"],
        streak_milestone=data.get("streak_milestone"),
        leveled_up=data["leveled_up"],
        new_level=data["new_level"],
        new_unlocks=data.get("new_unlocks", []),
        new_badges=get_badge_details(data.get("new_badge_names", []))
    )


@game.route(
    "/game/answer",
    methods=["POST"]
)
@login_required
def answer():

    first_id = session.get("species_one")
    second_id = session.get("species_two")

    if not first_id or not second_id:
        return redirect("/game")

    first = get_species_by_id(first_id)
    second = get_species_by_id(second_id)

    if not first or not second or first.id == second.id:
        return redirect("/game")

    chosen_id = int(
        request.form["answer"]
    )

    chosen = (
        first
        if chosen_id == first.id
        else second
    )

    correct = get_more_endangered(
        first,
        second
    )

    correct_answer = (
        chosen.id ==
        correct.id
    )

    previous_stickers = get_collected_species_ids(
        session["user_id"]
    )

    create_game_history(
        session["user_id"],
        first.id,
        second.id,
        chosen.id,
        int(correct_answer)
    )

    progress = get_progress(
        session["user_id"]
    )

    current_score = max(progress.score, 0)

    previous_streak = progress.current_streak

    streak_milestone = None

    if correct_answer:

        new_streak = progress.current_streak + 1
        points = calculate_score(new_streak)
        new_score = current_score + points

        session["streak_points_before"] = calculate_streak_points(
            previous_streak
        )
        session["streak_points_gained"] = points

        session["score_before"] = current_score
        session["score_change"] = points

        update_progress(
            session["user_id"],
            new_score,
            new_streak
        )

        score = new_score
        streak = new_streak

        if new_streak in (3, 5, 10, 20):

            streak_milestone = new_streak

    else:

        session.pop("streak_points_before", None)
        session.pop("streak_points_gained", None)

        losing_streak = get_losing_streak(
            session["user_id"]
        )

        new_streak = 0
        new_score = max(
            current_score + calculate_penalty(losing_streak),
            0
        )
        points = new_score - current_score

        session["score_before"] = current_score
        session["score_change"] = points

        update_progress(
            session["user_id"],
            new_score,
            new_streak
        )

        score = new_score
        streak = new_streak

    awarded = check_badges(session["user_id"])

    new_badge_names = set(session.get("new_badge_names", []))
    new_badge_names.update(awarded)
    session["new_badge_names"] = sorted(new_badge_names)

    new_badges = get_badge_details(awarded)

    session.pop("species_one", None)
    session.pop("species_two", None)

    new_level = get_level_info(score)["level"]

    leveled_up = new_level > get_level_info(current_score)["level"]

    new_sticker_ids = sorted(
        get_collected_species_ids(session["user_id"])
        - previous_stickers
    )

    session["game_result"] = {
        "first_id": first.id,
        "second_id": second.id,
        "chosen_id": chosen.id,
        "correct_id": correct.id,
        "correct_answer": correct_answer,
        "new_sticker_ids": new_sticker_ids,
        "score": score,
        "streak": streak,
        "points": points,
        "streak_milestone": streak_milestone,
        "leveled_up": leveled_up,
        "new_level": new_level,
        "new_unlocks": get_level_unlocks(new_level) if leveled_up else [],
        "new_badge_names": [
            badge["name"]
            for badge in new_badges
        ]
    }

    return redirect("/result")