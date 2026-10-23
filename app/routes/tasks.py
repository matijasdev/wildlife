from flask import (
    Blueprint,
    redirect,
    render_template,
    request,
    session
)

from app.queries.progress import get_progress, update_progress
from app.queries.tasks import record_claim

from app.services.tasks import get_task, get_task_board, current_period
from app.services.badges import check_badges
from app.services.auth_guard import login_required


tasks = Blueprint(
    "tasks",
    __name__
)


@tasks.route("/tasks")
@login_required
def board():

    user_id = session["user_id"]

    return render_template(
        "tasks.html",
        tasks=get_task_board(user_id),
        task_flash=session.pop("task_flash", None)
    )


@tasks.route("/tasks/claim", methods=["POST"])
@login_required
def claim():

    user_id = session["user_id"]

    task_key = request.form.get("task_key", "")

    destination = request.form.get("next", "")

    if destination not in ("/game", "/tasks"):

        destination = "/tasks"

    def fail(message):

        session["task_flash"] = message
        return redirect(destination)

    task, _board = get_task(user_id, task_key)

    if not task or not task["complete"]:

        return fail("That task is not ready to claim yet.")

    if task["claimed"]:

        return fail("Reward already claimed.")

    period = current_period(task_key)

    if not record_claim(user_id, task_key, period):

        return fail("Reward already claimed.")

    progress = get_progress(user_id)

    new_score = max(progress.score, 0) + task["reward"]

    update_progress(user_id, new_score, progress.current_streak)

    check_badges(user_id)

    if destination == "/game":

        session["suppress_new_species"] = True

    return redirect(destination)
