import re

from app.queries.progress import get_progress
from app.queries.game_history import (
    get_game_stats,
    get_discovered_species,
    get_comeback_win_count,
    get_game_day_count,
    get_correct_by_status,
    get_correct_comparisons_by_status,
    get_recent_accuracy
)
from app.queries.daily_history import (
    get_daily_numbers,
    get_daily_attempt_numbers,
    get_daily_results
)
from app.queries.species_visits import (
    get_visited_species_count,
    get_visited_biome_count
)
from app.queries.biomes import get_biomes
from app.queries.species import get_all_species
from app.queries.badges import get_user_badges

from app.services.daily import (
    get_best_daily_streak,
    get_best_correct_daily_streak,
    get_complete_daily_weekend_count,
    get_complete_daily_workweek_count
)
from app.services.badges import BADGE_CATALOG
from app.services.levels import get_level_info


ACHIEVEMENT_CATEGORY_ORDER = [
    "Streaks",
    "Daily",
    "Consistency",
    "Routine",
    "Discovery",
    "Biomes",
    "IUCN",
    "Volume",
    "Skill",
    "Progress"
]


# Accuracy is measured over recent play only, so improving actually pays
# off instead of being cancelled out by early mistakes.
ACCURACY_WINDOW = 100
DAILY_ACCURACY_WINDOW = 20


def _track(category, title, description, current, target, unit, milestones):

    current = max(current or 0, 0)
    target = max(target or 0, 1)

    next_milestone = next(
        (milestone for milestone in milestones if milestone > current),
        None
    )

    if next_milestone is None:
        next_label = ""
    elif unit == "%":
        next_label = f"{next_milestone}%"
    elif next_milestone == 1 and unit == "biomes":
        next_label = "1 biome"
    else:
        next_label = f"{next_milestone} {unit}"

    return {
        "category": category,
        "title": title,
        "anchor": "achievement-" + re.sub(
            r"[^a-z0-9]+",
            "-",
            f"{category}-{title}".lower()
        ).strip("-"),
        "description": description,
        "current": current,
        "target": target,
        "unit": unit,
        "percent": round(min(current / target, 1) * 100),
        "next": next_milestone,
        "next_label": next_label,
        "milestones": [
            {
                "value": milestone,
                "reached": current >= milestone,
                "next": milestone == next_milestone
            }
            for milestone in milestones
        ],
        "remaining": (
            max(next_milestone - current, 0)
            if next_milestone is not None
            else 0
        ),
        "complete": current >= target
    }


def get_achievements_overview(user_id):

    progress = get_progress(user_id)
    stats = get_game_stats(user_id)
    daily_numbers = get_daily_numbers(user_id)
    discovered = get_discovered_species(user_id)
    total_species = len(get_all_species())
    visited = get_visited_species_count(user_id)
    visited_biomes = get_visited_biome_count(user_id)
    biomes = get_biomes(user_id)

    completed_biomes = sum(
        1
        for biome in biomes
        if biome.total and biome.completed >= biome.total
    )

    games = stats.games or 0
    correct = stats.correct or 0

    accuracy = (
        get_recent_accuracy(user_id, ACCURACY_WINDOW)
        if games >= ACCURACY_WINDOW else 0
    )

    daily_attempt_numbers = get_daily_attempt_numbers(user_id)

    daily_results = get_daily_results(user_id)

    best_correct_daily_run = get_best_correct_daily_streak(
        daily_results
    )

    game_days = get_game_day_count(user_id)

    completed_weekends = get_complete_daily_weekend_count(
        daily_numbers
    )

    completed_workweeks = get_complete_daily_workweek_count(
        daily_numbers
    )

    correct_by_status = get_correct_by_status(user_id)

    correct_comparisons = get_correct_comparisons_by_status(user_id)

    best_daily_streak = get_best_daily_streak(daily_attempt_numbers)

    daily_attempts = len(daily_attempt_numbers)

    total_questions = games + daily_attempts

    recent_dailies = daily_results[-DAILY_ACCURACY_WINDOW:]

    daily_accuracy = (
        round(
            sum(1 for result in recent_dailies if result.correct)
            / len(recent_dailies) * 100
        )
        if len(recent_dailies) >= DAILY_ACCURACY_WINDOW else 0
    )

    comeback_wins = get_comeback_win_count(user_id)
    badges_earned = len(get_user_badges(user_id))
    level = get_level_info(progress.score)["level"]

    tracks = [
        _track(
            "Streaks",
            "Answer streak",
            "Build your best run of correct answers.",
            progress.best_streak,
            30,
            "in a row",
            [3, 7, 14, 20, 30]
        ),
        _track(
            "Streaks",
            "Century streak",
            "Push your best answer streak to 100.",
            progress.best_streak,
            100,
            "in a row",
            [50, 100]
        ),
        _track(
            "Streaks",
            "Daily streak",
            "Keep the blue flame alive on consecutive days.",
            best_daily_streak,
            30,
            "days",
            [3, 7, 14, 30]
        ),
        _track(
            "Daily",
            "Daily challenges solved",
            "Complete daily challenges correctly over time.",
            len(daily_numbers),
            30,
            "solved",
            [1, 10, 30]
        ),
        _track(
            "Daily",
            "Daily attendance",
            "Show up for the daily challenge, win or lose.",
            daily_attempts,
            50,
            "dailies",
            [10, 25, 50]
        ),
        _track(
            "Daily",
            "Daily commitment",
            "Keep showing up for the daily challenge.",
            daily_attempts,
            100,
            "dailies",
            [50, 100]
        ),
        _track(
            "Daily",
            "Daily accuracy",
            "Keep 80%+ accuracy across your last 20 daily challenges.",
            daily_accuracy,
            80,
            "%",
            [60, 70, 80]
        ),
        _track(
            "Consistency",
            "Game days",
            "Play on different days across the month.",
            game_days,
            30,
            "days",
            [7, 14, 30]
        ),
        _track(
            "Consistency",
            "Correct daily run",
            "Answer consecutive daily challenges correctly.",
            best_correct_daily_run,
            30,
            "in a row",
            [3, 7, 14, 30]
        ),
        _track(
            "Discovery",
            "Species discovered",
            "Meet every species through games and dailies.",
            discovered,
            total_species,
            "species",
            [10, 25, 40, total_species]
        ),
        _track(
            "Discovery",
            "Species pages visited",
            "Open the field guide for the species you discover.",
            visited,
            total_species,
            "pages",
            [10, 25, 40, total_species]
        ),
        _track(
            "Discovery",
            "Biomes visited",
            "Visit species from every biome.",
            visited_biomes,
            len(biomes) or 1,
            "biomes",
            [1, 3, len(biomes) or 1]
        ),
        _track(
            "Discovery",
            "Biomes completed",
            "Complete every species in a biome.",
            completed_biomes,
            len(biomes) or 1,
            "biomes",
            [1, 3, len(biomes) or 1]
        ),
        _track(
            "Skill",
            "Accuracy",
            "Keep 90%+ accuracy across your last 100 games.",
            accuracy,
            90,
            "%",
            [70, 80, 90]
        ),
        _track(
            "IUCN",
            "Vulnerable answers",
            "Answer Vulnerable species correctly.",
            correct_by_status.get("VU", 0),
            25,
            "correct",
            [10, 25]
        ),
        _track(
            "IUCN",
            "Endangered answers",
            "Answer Endangered species correctly.",
            correct_by_status.get("EN", 0),
            25,
            "correct",
            [10, 25]
        ),
        _track(
            "IUCN",
            "Critically Endangered answers",
            "Answer Critically Endangered species correctly.",
            correct_by_status.get("CR", 0),
            25,
            "correct",
            [10, 25]
        ),
        _track(
            "IUCN",
            "Near Threatened answers",
            "Answer Near Threatened species correctly.",
            correct_by_status.get("NT", 0),
            25,
            "correct",
            [10, 25]
        ),
        _track(
            "IUCN",
            "Least Concern comparisons",
            "Correctly answer rounds featuring a Least Concern species.",
            correct_comparisons.get("LC", 0),
            25,
            "correct",
            [10, 25]
        ),
        _track(
            "Skill",
            "Correct answers",
            "Answer correctly across all game modes.",
            correct,
            100,
            "correct",
            [10, 50, 100]
        ),
        _track(
            "Skill",
            "Answer mastery",
            "Reach 250 correct answers.",
            correct,
            250,
            "correct",
            [100, 250]
        ),
        _track(
            "Skill",
            "Answer legend",
            "Reach 500 correct answers.",
            correct,
            500,
            "correct",
            [250, 500]
        ),
        _track(
            "Skill",
            "Answer grandmaster",
            "Reach 1,000 correct answers.",
            correct,
            1000,
            "correct",
            [500, 1000]
        ),
        _track(
            "Skill",
            "Comeback wins",
            "Win after a run of three or more misses.",
            comeback_wins,
            5,
            "wins",
            [1, 3, 5]
        ),
        _track(
            "Progress",
            "Level reached",
            "Reach higher levels by earning XP.",
            level,
            10,
            "level",
            [3, 5, 10]
        ),
        _track(
            "Progress",
            "Badges earned",
            "Grow your badge collection.",
            badges_earned,
            len(BADGE_CATALOG),
            "badges",
            [5, 10, 20, 30, len(BADGE_CATALOG)]
        ),
        _track(
            "Progress",
            "Total XP",
            "Earn XP by answering correctly and building streaks.",
            progress.score,
            500,
            "XP",
            [100, 500]
        ),
        _track(
            "Progress",
            "Games played",
            "Play through the normal and daily challenges.",
            games,
            100,
            "games",
            [10, 50, 100]
        ),
        _track(
            "Progress",
            "Games veteran",
            "Play 250 games.",
            games,
            250,
            "games",
            [100, 250]
        ),
        _track(
            "Progress",
            "Games legend",
            "Play 500 games.",
            games,
            500,
            "games",
            [250, 500]
        ),
        _track(
            "Progress",
            "Games marathon",
            "Play 1,000 games.",
            games,
            1000,
            "games",
            [500, 1000]
        ),
        _track(
            "Progress",
            "XP grandmaster",
            "Earn 1,000 total XP.",
            progress.score,
            1000,
            "XP",
            [500, 1000]
        ),
        _track(
            "Consistency",
            "Century days",
            "Play on 100 different days.",
            game_days,
            100,
            "days",
            [30, 60, 100]
        ),
        _track(
            "Routine",
            "Weekend routine",
            "Complete both weekend dailies across 12 weekends.",
            completed_weekends,
            12,
            "weekends",
            [4, 12]
        ),
        _track(
            "Routine",
            "Workweek routine",
            "Complete Monday–Friday dailies across 12 weeks.",
            completed_workweeks,
            12,
            "weeks",
            [4, 12]
        ),
        _track(
            "Volume",
            "Questions answered",
            "Answer questions across games and dailies.",
            total_questions,
            500,
            "questions",
            [100, 250, 500]
        ),
        _track(
            "Skill",
            "Comeback veteran",
            "Win after a run of three or more misses, 10 times.",
            comeback_wins,
            10,
            "wins",
            [5, 10]
        ),
        _track(
            "Streaks",
            "Perfect run",
            "Reach a 10 answer streak.",
            progress.best_streak,
            10,
            "in a row",
            [5, 10]
        ),
        _track(
            "Streaks",
            "Unstoppable",
            "Reach a 50 answer streak.",
            progress.best_streak,
            50,
            "in a row",
            [20, 50]
        ),
        _track(
            "Daily",
            "Daily warmup",
            "Play 10 daily challenges.",
            daily_attempts,
            10,
            "dailies",
            [3, 10]
        ),
        _track(
            "Daily",
            "Daily fortnight",
            "Keep a daily streak going for 14 days.",
            best_daily_streak,
            14,
            "days",
            [7, 14]
        ),
        _track(
            "Daily",
            "Weekend starter",
            "Complete a weekend of dailies.",
            completed_weekends,
            4,
            "weekends",
            [1, 4]
        ),
        _track(
            "Daily",
            "Workweek starter",
            "Complete a Monday–Friday daily week.",
            completed_workweeks,
            4,
            "weeks",
            [1, 4]
        ),
        _track(
            "Consistency",
            "Regular days",
            "Play on 7 different days.",
            game_days,
            7,
            "days",
            [3, 7]
        ),
        _track(
            "Consistency",
            "Committed days",
            "Play on 14 different days.",
            game_days,
            14,
            "days",
            [7, 14]
        ),
        _track(
            "Consistency",
            "Dedicated days",
            "Play on 60 different days.",
            game_days,
            60,
            "days",
            [30, 60]
        ),
        _track(
            "Discovery",
            "First discoveries",
            "Discover your first 10 species.",
            discovered,
            10,
            "species",
            [1, 5, 10]
        ),
        _track(
            "Discovery",
            "First visits",
            "Visit your first 10 species pages.",
            visited,
            10,
            "pages",
            [1, 5, 10]
        ),
        _track(
            "Discovery",
            "Explorer visits",
            "Visit 25 species pages.",
            visited,
            25,
            "pages",
            [10, 25]
        ),
        _track(
            "Discovery",
            "Biome starter",
            "Visit species from 3 biomes.",
            visited_biomes,
            3,
            "biomes",
            [1, 3]
        ),
        _track(
            "IUCN",
            "Vulnerable expert",
            "Answer 50 Vulnerable species correctly.",
            correct_by_status.get("VU", 0),
            50,
            "correct",
            [25, 50]
        ),
        _track(
            "IUCN",
            "Endangered expert",
            "Answer 50 Endangered species correctly.",
            correct_by_status.get("EN", 0),
            50,
            "correct",
            [25, 50]
        ),
        _track(
            "IUCN",
            "Critically Endangered expert",
            "Answer 50 Critically Endangered species correctly.",
            correct_by_status.get("CR", 0),
            50,
            "correct",
            [25, 50]
        ),
        _track(
            "IUCN",
            "Near Threatened expert",
            "Answer 50 Near Threatened species correctly.",
            correct_by_status.get("NT", 0),
            50,
            "correct",
            [25, 50]
        ),
        _track(
            "IUCN",
            "Least Concern expert",
            "Correctly answer 50 rounds featuring a Least Concern species.",
            correct_comparisons.get("LC", 0),
            50,
            "correct",
            [25, 50]
        ),
        _track(
            "Volume",
            "Questions regular",
            "Answer 100 questions across games and dailies.",
            total_questions,
            100,
            "questions",
            [25, 100]
        ),
        _track(
            "Volume",
            "Questions champion",
            "Answer 1,000 questions across games and dailies.",
            total_questions,
            1000,
            "questions",
            [500, 1000]
        ),
        _track(
            "Skill",
            "Comeback legend",
            "Win after a run of three or more misses, 25 times.",
            comeback_wins,
            25,
            "wins",
            [10, 25]
        ),
        _track(
            "Skill",
            "Answer sage",
            "Reach 2,000 correct answers.",
            correct,
            2000,
            "correct",
            [1000, 2000]
        ),
        _track(
            "Progress",
            "Level adept",
            "Reach Level 5.",
            level,
            5,
            "level",
            [3, 5]
        ),
        _track(
            "Progress",
            "Level champion",
            "Reach Level 15.",
            level,
            15,
            "level",
            [8, 15]
        ),
        _track(
            "Progress",
            "Level expert",
            "Reach Level 20.",
            level,
            20,
            "level",
            [15, 20]
        ),
        _track(
            "Progress",
            "Level legend",
            "Reach Level 25.",
            level,
            25,
            "level",
            [11, 15, 25]
        ),
        _track(
            "Progress",
            "Level veteran",
            "Reach Level 30.",
            level,
            30,
            "level",
            [25, 30]
        ),
        _track(
            "Progress",
            "Level paragon",
            "Reach Level 40.",
            level,
            40,
            "level",
            [30, 40]
        ),
        _track(
            "Progress",
            "Level mythic",
            "Reach Level 50.",
            level,
            50,
            "level",
            [40, 50]
        ),
        _track(
            "Progress",
            "Level ascendant",
            "Reach Level 60.",
            level,
            60,
            "level",
            [50, 60]
        ),
        _track(
            "Progress",
            "Level celestial",
            "Reach Level 70.",
            level,
            70,
            "level",
            [60, 70]
        ),
        _track(
            "Progress",
            "Level apex",
            "Reach Level 80.",
            level,
            80,
            "level",
            [70, 80]
        ),
        _track(
            "Progress",
            "Level immortal",
            "Reach Level 90.",
            level,
            90,
            "level",
            [80, 90]
        ),
        _track(
            "Progress",
            "Level centurion",
            "Reach the maximum Level 100.",
            level,
            100,
            "level",
            [90, 100]
        ),
        _track(
            "Progress",
            "XP master",
            "Earn 2,500 total XP.",
            progress.score,
            2500,
            "XP",
            [1000, 2500]
        ),
        _track(
            "Progress",
            "Games ultra",
            "Play 2,000 games.",
            games,
            2000,
            "games",
            [1000, 2000]
        ),
        _track(
            "Streaks",
            "Legendary streak",
            "Reach a 100 answer streak.",
            progress.best_streak,
            100,
            "in a row",
            [50, 100]
        ),
        _track(
            "Daily",
            "Daily veteran",
            "Play 25 daily challenges.",
            daily_attempts,
            25,
            "dailies",
            [10, 25]
        )
    ]

    for biome in biomes:

        biome_total = biome.total or 1

        tracks.append(
            _track(
                "Biomes",
                f"{biome.biome} completion",
                f"Complete every species in {biome.biome}.",
                biome.completed,
                biome_total,
                "species",
                [max(1, biome_total // 2), biome_total]
            )
        )

    categories = []

    for category in ACHIEVEMENT_CATEGORY_ORDER:

        items = [
            track
            for track in tracks
            if track["category"] == category
        ]

        if not items:
            continue

        categories.append({
            "name": category,
            "tracks": items,
            "complete": sum(1 for track in items if track["complete"]),
            "total": len(items)
        })

    complete = sum(1 for track in tracks if track["complete"])

    return {
        "categories": categories,
        "complete": complete,
        "total": len(tracks),
        "percent": round(complete / len(tracks) * 100) if tracks else 0
    }


ACHIEVEMENT_PREVIEW_ORDER = [
    "Answer streak",
    "Daily streak",
    "Accuracy"
]


def get_achievement_preview(user_id, overview=None):

    overview = overview or get_achievements_overview(user_id)

    tracks = {
        track["title"]: track
        for category in overview["categories"]
        for track in category["tracks"]
    }

    return [
        tracks[title]
        for title in ACHIEVEMENT_PREVIEW_ORDER
        if title in tracks
    ]
