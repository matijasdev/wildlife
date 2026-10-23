import logging

from flask import Flask

from app.config import Config
from app.database import engine, metadata, ensure_schema

import app.models
from app.logging import setup_logging


def create_app():

    app = Flask(__name__)

    app.config.from_object(Config)


    metadata.create_all(engine)

    ensure_schema()


    from app.routes.main import main
    from app.routes.game import game
    from app.routes.auth import auth
    from app.routes.species import species_page
    from app.routes.profile import profile
    from app.routes.tasks import tasks
    from app.errors import register_error_handlers
    from flask_wtf.csrf import CSRFProtect
    from app.routes.daily import daily


    app.register_blueprint(profile)
    app.register_blueprint(main)
    app.register_blueprint(game)
    app.register_blueprint(auth)
    app.register_blueprint(species_page)
    app.register_blueprint(tasks)
    register_error_handlers(app)
    app.register_blueprint(daily)

    csrf = CSRFProtect()

    csrf.init_app(app)

    setup_logging()

    if app.config["SECRET_KEY"] == Config.DEFAULT_SECRET_KEY:

        logging.warning(
            "SECRET_KEY is not set; using the development default. "
            "Set SECRET_KEY in .env before deploying."
        )

    register_nav_stats(app)

    register_task_settlement(app)

    app.jinja_env.globals["species_image_version"] = "20261024i"

    return app



def register_task_settlement(app):

    from datetime import date, datetime

    from flask import request, session

    from app.services.tasks import (
        auto_claim_current_tasks,
        settle_expired_tasks
    )


    @app.before_request
    def settle_tasks():

        if request.endpoint in (None, "static"):

            return

        user_id = session.get("user_id")

        if not user_id:

            return

        now = datetime.now()

        today = date.today()

        cache_key = f"{today.isoformat()}|{today.strftime('%G-W%V')}"

        paid = []

        if session.get("tasks_settled") != cache_key:

            try:

                paid += settle_expired_tasks(user_id, today)
                session["tasks_settled"] = cache_key

            except Exception:

                app.logger.exception("Could not settle expired tasks")

        minute_key = now.strftime("%Y-%m-%dT%H:%M")

        if session.get("tasks_auto_minute") != minute_key:

            try:

                paid += auto_claim_current_tasks(user_id, now)
                session["tasks_auto_minute"] = minute_key

            except Exception:

                app.logger.exception("Could not auto-claim tasks")

        if paid:

            total = sum(task["reward"] for task in paid)

            labels = ", ".join(task["label"] for task in paid)

            session["task_flash"] = (
                f"Auto-claimed {labels} for +{total} XP."
            )



def register_nav_stats(app):

    from flask import session

    from app.queries.progress import get_progress
    from app.queries.daily_history import (
        get_daily_numbers,
        get_daily_attempt_numbers
    )
    from app.queries.game_history import get_game_stats
    from app.services.daily import (
        get_daily_streak,
        get_best_daily_streak,
        time_until_next_daily
    )
    from app.services.levels import get_level_info
    from app.services.rewards import get_active_cosmetics


    @app.context_processor
    def nav_stats():

        user_id = session.get("user_id")

        if not user_id:

            return {"nav_stats": None, "active_cosmetics": None}

        try:

            progress = get_progress(user_id)

        except Exception:

            return {"nav_stats": None, "active_cosmetics": None}

        if not progress:

            return {"nav_stats": None, "active_cosmetics": None}

        try:

            daily_attempts = get_daily_attempt_numbers(user_id)

            daily_streak = get_daily_streak(daily_attempts)
            best_daily_streak = get_best_daily_streak(daily_attempts)
            next_daily_in = time_until_next_daily()

        except Exception:

            daily_streak = 0
            best_daily_streak = 0
            next_daily_in = ""

        try:

            stats = get_game_stats(user_id)

            games = stats.games or 0
            correct = stats.correct or 0

            accuracy = (
                round(correct / games * 100)
                if games else 0
            )

        except Exception:

            games = 0
            accuracy = 0

        return {
            "nav_stats": {
                "score": progress.score,
                "streak": progress.current_streak,
                "best_streak": progress.best_streak,
                "daily_streak": daily_streak,
                "best_daily_streak": best_daily_streak,
                "next_daily_in": next_daily_in,
                "games": games,
                "accuracy": accuracy,
                "level": get_level_info(progress.score)
            },
            "active_cosmetics": get_active_cosmetics(user_id)
        }