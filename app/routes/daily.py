from flask import (
    Blueprint,
    redirect,
    render_template,
    request,
    session
)

from app.queries.species import get_species_by_id
from app.services.game_logic import get_more_endangered
from app.services.auth_guard import login_required
from app.services.badges import check_badges
from app.services.daily import (
    get_daily_species_pair,
    daily_number,
    get_daily_streak,
    time_until_next_daily,
    build_daily_calendar
)
from app.services.stickers import get_collected_species_ids
from app.services.tasks import claim_streak_reward
from app.queries.daily_history import (
    get_daily_history,
    create_daily_history,
    get_daily_numbers,
    get_daily_attempt_numbers
)


daily = Blueprint(
    "daily",
    __name__
)


def parse_month(value):

    if "-" not in value:
        return None, None

    parts = value.split("-", 1)

    try:

        year = int(parts[0])
        month = int(parts[1])

    except ValueError:
        return None, None

    if not 1 <= month <= 12:
        return None, None

    return year, month


@daily.route("/daily/calendar")
@login_required
def calendar_view():

    daily_attempts = get_daily_attempt_numbers(
        session["user_id"]
    )

    year, month = parse_month(
        request.args.get("month", "")
    )

    return render_template(
        "daily_calendar.html",
        calendar=build_daily_calendar(
            session["user_id"], year, month
        ),
        daily_streak=get_daily_streak(daily_attempts),
        next_daily_in=time_until_next_daily()
    )


@daily.route("/daily")
@login_required
def play():

    number = daily_number()

    year, month = parse_month(
        request.args.get("month", "")
    )

    history = get_daily_history(
        session["user_id"],
        number
    )

    if history:
        return render_template(
            "daily_completed.html",
            next_daily_in=time_until_next_daily(),
            calendar=build_daily_calendar(
                session["user_id"], year, month
            )
        )

    first, second = get_daily_species_pair()

    session["daily_species_one"] = first.id
    session["daily_species_two"] = second.id

    return render_template(
        "daily.html",
        first=first,
        second=second
    )


@daily.route("/daily/result")
@login_required
def result():

    data = session.get("daily_result")

    if not data:
        return redirect("/daily/calendar")

    first = get_species_by_id(data["first_id"])
    second = get_species_by_id(data["second_id"])
    chosen = get_species_by_id(data["chosen_id"])
    correct = get_species_by_id(data["correct_id"])

    if not first or not second or not chosen or not correct:
        session.pop("daily_result", None)
        return redirect("/daily/calendar")

    new_stickers = [
        animal
        for animal in (
            get_species_by_id(animal_id)
            for animal_id in data.get("new_sticker_ids", [])
        )
        if animal
    ]

    if data.get("new_sticker_ids"):
        session["daily_result"] = {
            **data,
            "new_sticker_ids": []
        }

    return render_template(
        "daily_result.html",
        first=first,
        second=second,
        chosen=chosen,
        correct=correct,
        correct_answer=data["correct_answer"],
        new_stickers=new_stickers,
        daily_streak=data["daily_streak"],
        streak_reward=data.get("streak_reward")
    )


@daily.route("/daily/answer", methods=["POST"])
@login_required
def answer():

    number = daily_number()

    history = get_daily_history(
        session["user_id"],
        number
    )

    if history:
        return render_template(
            "daily_completed.html",
            next_daily_in=time_until_next_daily(),
            calendar=build_daily_calendar(session["user_id"])
        )


    first_id = session.get("daily_species_one")
    second_id = session.get("daily_species_two")

    if not first_id or not second_id:
        return redirect("/daily")

    first = get_species_by_id(first_id)
    second = get_species_by_id(second_id)

    if not first or not second or first.id == second.id:
        return redirect("/daily")

    chosen_id = int(request.form["answer"])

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
        chosen.id == correct.id
    )

    previous_stickers = get_collected_species_ids(
        session["user_id"]
    )

    create_daily_history(
        session["user_id"],
        daily_number(),
        first.id,
        second.id,
        chosen.id,
        int(correct_answer)
    )

    awarded = check_badges(session["user_id"])

    new_badge_names = set(session.get("new_badge_names", []))
    new_badge_names.update(awarded)
    session["new_badge_names"] = sorted(new_badge_names)

    daily_attempts = get_daily_attempt_numbers(
        session["user_id"]
    )

    daily_streak = get_daily_streak(
        daily_attempts
    )

    streak_reward = claim_streak_reward(
        session["user_id"],
        daily_streak
    )

    new_sticker_ids = sorted(
        get_collected_species_ids(session["user_id"])
        - previous_stickers
    )

    session["daily_result"] = {
        "first_id": first.id,
        "second_id": second.id,
        "chosen_id": chosen.id,
        "correct_id": correct.id,
        "correct_answer": correct_answer,
        "new_sticker_ids": new_sticker_ids,
        "daily_streak": daily_streak,
        "streak_reward": streak_reward
    }

    return redirect("/daily/result")