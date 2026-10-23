from sqlalchemy import delete, insert, select

from app.database import engine
from app.models import badges

from app.queries.badges import get_user_badges
from app.queries.progress import get_progress
from app.queries.biomes import get_biomes
from app.queries.species import get_all_species
from app.queries.game_history import (
    get_game_stats,
    get_discovered_species,
    has_comeback_win,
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
from app.services.levels import get_level_info
from app.services.daily import (
    get_best_daily_streak,
    get_best_correct_daily_streak,
    get_complete_daily_weekend_count,
    get_complete_daily_workweek_count,
    has_complete_daily_weekend,
    has_complete_daily_workweek
)


STREAK_BADGES = {
    3: "Getting Started",
    7: "Wildlife Expert",
    14: "Conservationist",
    30: "Wildlife Guardian"
}


BADGE_CATALOG = [
    {
        "name": "First Steps",
        "icon": "🐾",
        "description": "Play your first game"
    },
    {
        "name": "Getting Started",
        "icon": "🌱",
        "description": "Reach a 3 answer streak"
    },
    {
        "name": "Wildlife Expert",
        "icon": "🦉",
        "description": "Reach a 7 answer streak"
    },
    {
        "name": "Conservationist",
        "icon": "🌍",
        "description": "Reach a 14 answer streak"
    },
    {
        "name": "Untouchable",
        "icon": "👑",
        "description": "Reach a 20 answer streak"
    },
    {
        "name": "Wildlife Guardian",
        "icon": "🛡️",
        "description": "Reach a 30 answer streak"
    },
    {
        "name": "Immortal",
        "icon": "♾️",
        "description": "Reach a 50 answer streak"
    },
    {
        "name": "Streak Legend",
        "icon": "🌠",
        "description": "Reach a 100 answer streak"
    },
    {
        "name": "Perfect Ten",
        "icon": "🎯",
        "description": "Answer 10 in a row correctly"
    },
    {
        "name": "Sharp Eye",
        "icon": "🔍",
        "description": "80% accuracy over your last 10 games"
    },
    {
        "name": "Species Seeker",
        "icon": "📖",
        "description": "Discover 10 species"
    },
    {
        "name": "Trailblazer",
        "icon": "🗺️",
        "description": "Visit 10 species pages"
    },
    {
        "name": "Globetrotter",
        "icon": "🌐",
        "description": "Visit 25 species pages"
    },
    {
        "name": "Field Researcher",
        "icon": "🔬",
        "description": "Visit 40 species pages"
    },
    {
        "name": "Daily Spark",
        "icon": "✨",
        "description": "Play the daily challenge 3 days in a row"
    },
    {
        "name": "Daily Flame",
        "icon": "🔥",
        "description": "Play the daily challenge 7 days in a row"
    },
    {
        "name": "Daily Dynamo",
        "icon": "⚡",
        "description": "Play the daily challenge 14 days in a row"
    },
    {
        "name": "Daily Legend",
        "icon": "🏅",
        "description": "Play the daily challenge 30 days in a row"
    },
    {
        "name": "Daily Sharp",
        "icon": "📈",
        "description": "80% accuracy over your last 20 dailies"
    },
    {
        "name": "Daily Perfection",
        "icon": "🟢",
        "description": "Answer 7 consecutive dailies correctly"
    },
    {
        "name": "Daily Sage",
        "icon": "🔮",
        "description": "Answer 30 consecutive dailies correctly"
    },
    {
        "name": "Daily Marathon",
        "icon": "🏁",
        "description": "Play 100 daily challenges"
    },
    {
        "name": "Calendar Keeper",
        "icon": "📅",
        "description": "Complete 30 daily challenges correctly"
    },
    {
        "name": "Daily Devotee",
        "icon": "🏵️",
        "description": "Complete 100 daily challenges correctly"
    },
    {
        "name": "Daily Regular",
        "icon": "📆",
        "description": "Play 10 daily challenges"
    },
    {
        "name": "Daily Historian",
        "icon": "📊",
        "description": "Play 50 daily challenges"
    },
    {
        "name": "Weekend Warrior",
        "icon": "🗓️",
        "description": "Complete a Saturday and Sunday daily"
    },
    {
        "name": "Weekend Regular",
        "icon": "🏕️",
        "description": "Complete 4 weekends of dailies"
    },
    {
        "name": "Weekend Legend",
        "icon": "🎪",
        "description": "Complete 12 weekends of dailies"
    },
    {
        "name": "Weekday Warrior",
        "icon": "💼",
        "description": "Complete Monday–Friday dailies in one week"
    },
    {
        "name": "Workweek Regular",
        "icon": "🏢",
        "description": "Complete 4 Monday–Friday daily weeks"
    },
    {
        "name": "Workweek Legend",
        "icon": "🏙️",
        "description": "Complete 12 Monday–Friday daily weeks"
    },
    {
        "name": "Century Club",
        "icon": "💯",
        "description": "Reach 100 total XP"
    },
    {
        "name": "XP Legend",
        "icon": "🌟",
        "description": "Reach 500 total XP"
    },
    {
        "name": "Marathon",
        "icon": "🏃",
        "description": "Play 50 games"
    },
    {
        "name": "Veteran",
        "icon": "🎖️",
        "description": "Play 100 games"
    },
    {
        "name": "Collector",
        "icon": "🗃️",
        "description": "Discover 25 species"
    },
    {
        "name": "Field Guide",
        "icon": "📚",
        "description": "Discover 40 species"
    },
    {
        "name": "Naturalist",
        "icon": "🌿",
        "description": "Discover 45 species"
    },
    {
        "name": "Comeback Kid",
        "icon": "💪",
        "description": "Win after 3 consecutive misses"
    },
    {
        "name": "Comeback King",
        "icon": "🦅",
        "description": "Win after 5 consecutive misses"
    },
    {
        "name": "Sharpshooter",
        "icon": "🏹",
        "description": "90% accuracy over your last 25 games"
    },
    {
        "name": "Perfectionist",
        "icon": "💎",
        "description": "Answer 20 in a row correctly"
    },
    {
        "name": "Flawless",
        "icon": "🥇",
        "description": "Answer 50 in a row correctly"
    },
    {
        "name": "Answer Centurion",
        "icon": "💡",
        "description": "Answer 100 questions correctly"
    },
    {
        "name": "Quiz Veteran",
        "icon": "🧮",
        "description": "Answer 500 questions across games and dailies"
    },
    {
        "name": "Trivia Master",
        "icon": "🧠",
        "description": "Answer 50 questions correctly"
    },
    {
        "name": "Biome Tourist",
        "icon": "🧳",
        "description": "Visit species from 5 biomes"
    },
    {
        "name": "Desert Dweller",
        "icon": "🏜️",
        "description": "Complete every Desert species"
    },
    {
        "name": "Forest Friend",
        "icon": "🌲",
        "description": "Complete every Forest species"
    },
    {
        "name": "Freshwater Guardian",
        "icon": "💧",
        "description": "Complete every Freshwater species"
    },
    {
        "name": "Grassland Explorer",
        "icon": "🌾",
        "description": "Complete every Grassland species"
    },
    {
        "name": "Ocean Protector",
        "icon": "🌊",
        "description": "Complete every Ocean species"
    },
    {
        "name": "Mountain Wanderer",
        "icon": "🏔️",
        "description": "Complete every Mountains species"
    },
    {
        "name": "Coastal Custodian",
        "icon": "🏖️",
        "description": "Complete every Coastal species"
    },
    {
        "name": "Regular Player",
        "icon": "🕹️",
        "description": "Play on 7 different days"
    },
    {
        "name": "Dedicated",
        "icon": "🧱",
        "description": "Play on 30 different days"
    },
    {
        "name": "Atlas",
        "icon": "📍",
        "description": "Visit every species page"
    },
    {
        "name": "Vulnerable Voice",
        "icon": "🟡",
        "description": "Answer 25 Vulnerable species correctly"
    },
    {
        "name": "Endangered Ally",
        "icon": "🟠",
        "description": "Answer 25 Endangered species correctly"
    },
    {
        "name": "Critically Endangered Champion",
        "icon": "🔴",
        "description": "Answer 25 Critically Endangered species correctly"
    },
    {
        "name": "Near Threatened Ally",
        "icon": "🟡",
        "description": "Answer 25 Near Threatened species correctly"
    },
    {
        "name": "Least Concern Guardian",
        "icon": "🟢",
        "description": "Correctly compare 25 Least Concern species"
    },
    {
        "name": "Biome Explorer",
        "icon": "🏞️",
        "description": "Complete 3 biomes"
    },
    {
        "name": "Biome Master",
        "icon": "🧭",
        "description": "Complete a whole biome"
    },
    {
        "name": "Biome Champion",
        "icon": "🌎",
        "description": "Complete every biome"
    },
    {
        "name": "Completionist",
        "icon": "🏆",
        "description": "Discover every species"
    },
    {
        "name": "Badge Collector",
        "icon": "🎁",
        "description": "Earn 20 badges"
    },
    {
        "name": "XP Titan",
        "icon": "💠",
        "description": "Reach 1,000 total XP"
    },
    {
        "name": "Badge Curator",
        "icon": "🏛️",
        "description": "Earn 40 badges"
    },
    {
        "name": "Rising Star",
        "icon": "⭐",
        "description": "Reach Level 5"
    },
    {
        "name": "Ascendant",
        "icon": "💫",
        "description": "Reach Level 10"
    },
    {
        "name": "Game Initiate",
        "icon": "🎮",
        "description": "Play 5 games"
    },
    {
        "name": "Game Enthusiast",
        "icon": "🕹️",
        "description": "Play 20 games"
    },
    {
        "name": "Game Addict",
        "icon": "🎰",
        "description": "Play 250 games"
    },
    {
        "name": "Game Immortal",
        "icon": "🧿",
        "description": "Play 1,000 games"
    },
    {
        "name": "Correct Starter",
        "icon": "✅",
        "description": "Answer 25 questions correctly"
    },
    {
        "name": "Correct Veteran",
        "icon": "🎯",
        "description": "Answer 250 questions correctly"
    },
    {
        "name": "Correct Sage",
        "icon": "🪄",
        "description": "Answer 500 questions correctly"
    },
    {
        "name": "Correct Immortal",
        "icon": "🌌",
        "description": "Answer 1,000 questions correctly"
    },
    {
        "name": "Vulnerable Veteran",
        "icon": "🟡",
        "description": "Answer 10 Vulnerable species correctly"
    },
    {
        "name": "Endangered Veteran",
        "icon": "🟠",
        "description": "Answer 10 Endangered species correctly"
    },
    {
        "name": "Critical Veteran",
        "icon": "🔴",
        "description": "Answer 10 Critically Endangered species correctly"
    },
    {
        "name": "Near Threatened Veteran",
        "icon": "🟡",
        "description": "Answer 10 Near Threatened species correctly"
    },
    {
        "name": "Least Concern Aware",
        "icon": "🟢",
        "description": "Correctly compare 10 Least Concern species"
    },
    {
        "name": "Biome Nomad",
        "icon": "🏜️",
        "description": "Visit species from 3 biomes"
    },
    {
        "name": "Level Apprentice",
        "icon": "🥉",
        "description": "Reach Level 3"
    },
    {
        "name": "Level Master",
        "icon": "🎓",
        "description": "Reach Level 8"
    },
    {
        "name": "Level Legend",
        "icon": "👑",
        "description": "Reach Level 11"
    },
    {
        "name": "Level Voyager",
        "icon": "🧭",
        "description": "Reach Level 15"
    },
    {
        "name": "Level Veteran",
        "icon": "🛡️",
        "description": "Reach Level 20"
    },
    {
        "name": "Level Elite",
        "icon": "🏅",
        "description": "Reach Level 25"
    },
    {
        "name": "Level Champion",
        "icon": "🏆",
        "description": "Reach Level 30"
    },
    {
        "name": "Level Paragon",
        "icon": "🌟",
        "description": "Reach Level 40"
    },
    {
        "name": "Level Mythic",
        "icon": "🔮",
        "description": "Reach Level 50"
    },
    {
        "name": "Level Ascendant",
        "icon": "🌠",
        "description": "Reach Level 60"
    },
    {
        "name": "Level Celestial",
        "icon": "🌌",
        "description": "Reach Level 70"
    },
    {
        "name": "Level Apex",
        "icon": "🦅",
        "description": "Reach Level 80"
    },
    {
        "name": "Level Immortal",
        "icon": "♾️",
        "description": "Reach Level 90"
    },
    {
        "name": "Level Centurion",
        "icon": "💯",
        "description": "Reach Level 100"
    },
    {
        "name": "XP Ascendant",
        "icon": "⚜️",
        "description": "Reach 2,500 total XP"
    },
    {
        "name": "Discovery Starter",
        "icon": "🔎",
        "description": "Discover 5 species"
    },
    {
        "name": "Visit Starter",
        "icon": "🚩",
        "description": "Visit 5 species pages"
    },
    {
        "name": "Weekend Starter",
        "icon": "🌅",
        "description": "Complete a weekend of dailies"
    },
    {
        "name": "Workweek Starter",
        "icon": "🗂️",
        "description": "Complete a Monday–Friday daily week"
    }
]


BADGE_CATEGORY_ORDER = [
    "Getting Started",
    "Streaks",
    "Daily",
    "Consistency",
    "Routine",
    "Discovery",
    "Biomes",
    "IUCN",
    "Volume",
    "Skill",
    "Milestones"
]


BADGE_CATEGORY_BY_NAME = {
    "First Steps": "Getting Started",
    "Getting Started": "Streaks",
    "Wildlife Expert": "Streaks",
    "Conservationist": "Streaks",
    "Untouchable": "Streaks",
    "Wildlife Guardian": "Streaks",
    "Immortal": "Streaks",
    "Streak Legend": "Streaks",
    "Perfect Ten": "Streaks",
    "Daily Spark": "Daily",
    "Daily Flame": "Daily",
    "Daily Dynamo": "Daily",
    "Daily Legend": "Daily",
    "Daily Sharp": "Daily",
    "Daily Regular": "Daily",
    "Daily Historian": "Daily",
    "Daily Perfection": "Daily",
    "Daily Sage": "Daily",
    "Daily Marathon": "Daily",
    "Calendar Keeper": "Daily",
    "Daily Devotee": "Daily",
    "Weekend Warrior": "Daily",
    "Weekend Regular": "Routine",
    "Weekend Legend": "Routine",
    "Weekday Warrior": "Daily",
    "Workweek Regular": "Routine",
    "Workweek Legend": "Routine",
    "Species Seeker": "Discovery",
    "Collector": "Discovery",
    "Field Guide": "Discovery",
    "Naturalist": "Discovery",
    "Trailblazer": "Discovery",
    "Globetrotter": "Discovery",
    "Field Researcher": "Discovery",
    "Atlas": "Discovery",
    "Vulnerable Voice": "IUCN",
    "Endangered Ally": "IUCN",
    "Critically Endangered Champion": "IUCN",
    "Near Threatened Ally": "IUCN",
    "Least Concern Guardian": "IUCN",
    "Desert Dweller": "Biomes",
    "Forest Friend": "Biomes",
    "Freshwater Guardian": "Biomes",
    "Grassland Explorer": "Biomes",
    "Ocean Protector": "Biomes",
    "Mountain Wanderer": "Biomes",
    "Coastal Custodian": "Biomes",
    "Biome Tourist": "Discovery",
    "Biome Explorer": "Discovery",
    "Biome Master": "Discovery",
    "Biome Champion": "Discovery",
    "Completionist": "Discovery",
    "Sharp Eye": "Skill",
    "Sharpshooter": "Skill",
    "Perfectionist": "Skill",
    "Flawless": "Skill",
    "Answer Centurion": "Skill",
    "Quiz Veteran": "Volume",
    "Trivia Master": "Skill",
    "Comeback Kid": "Skill",
    "Comeback King": "Skill",
    "Century Club": "Milestones",
    "XP Legend": "Milestones",
    "Marathon": "Milestones",
    "Veteran": "Milestones",
    "Regular Player": "Consistency",
    "Dedicated": "Consistency",
    "Badge Collector": "Milestones",
    "Badge Curator": "Milestones",
    "Rising Star": "Milestones",
    "Ascendant": "Milestones",
    "XP Titan": "Milestones",
    "Game Initiate": "Volume",
    "Game Enthusiast": "Volume",
    "Game Addict": "Volume",
    "Game Immortal": "Volume",
    "Correct Starter": "Skill",
    "Correct Veteran": "Skill",
    "Correct Sage": "Skill",
    "Correct Immortal": "Skill",
    "Vulnerable Veteran": "IUCN",
    "Endangered Veteran": "IUCN",
    "Critical Veteran": "IUCN",
    "Near Threatened Veteran": "IUCN",
    "Least Concern Aware": "IUCN",
    "Biome Nomad": "Discovery",
    "Level Apprentice": "Milestones",
    "Level Master": "Milestones",
    "Level Legend": "Milestones",
    "Level Voyager": "Milestones",
    "Level Veteran": "Milestones",
    "Level Elite": "Milestones",
    "Level Champion": "Milestones",
    "Level Paragon": "Milestones",
    "Level Mythic": "Milestones",
    "Level Ascendant": "Milestones",
    "Level Celestial": "Milestones",
    "Level Apex": "Milestones",
    "Level Immortal": "Milestones",
    "Level Centurion": "Milestones",
    "XP Ascendant": "Milestones",
    "Discovery Starter": "Discovery",
    "Visit Starter": "Discovery",
    "Weekend Starter": "Routine",
    "Workweek Starter": "Routine"
}


BADGE_PREVIEW_ORDER = [
    "First Steps",
    "Getting Started",
    "Daily Spark",
    "Species Seeker",
    "Trailblazer",
    "Sharp Eye",
    "Century Club",
    "Biome Master"
]


def has_badge(
    user_id,
    badge_name
):

    query = (
        select(badges)
        .where(
            (badges.c.user_id == user_id)
            &
            (badges.c.badge_name == badge_name)
        )
    )


    with engine.connect() as connection:

        result = connection.execute(query)

        return result.fetchone() is not None



def award_badge(
    user_id,
    badge_name
):

    if has_badge(
        user_id,
        badge_name
    ):
        return


    query = insert(badges).values(
        user_id=user_id,
        badge_name=badge_name
    )


    with engine.begin() as connection:

        connection.execute(query)



def remove_badge(
    user_id,
    badge_name
):

    query = (
        delete(badges)
        .where(
            (badges.c.user_id == user_id)
            &
            (badges.c.badge_name == badge_name)
        )
    )

    with engine.begin() as connection:

        connection.execute(query)


def check_badges(user_id):

    progress = get_progress(user_id)

    stats = get_game_stats(user_id)

    games = stats.games or 0

    correct = stats.correct or 0

    best_streak = progress.best_streak

    level = get_level_info(progress.score)["level"]

    discovered = get_discovered_species(user_id)

    total_species = len(get_all_species())

    game_days = get_game_day_count(user_id)

    correct_by_status = get_correct_by_status(user_id)

    correct_comparisons = get_correct_comparisons_by_status(user_id)

    daily_numbers = get_daily_numbers(user_id)

    daily_attempt_numbers = get_daily_attempt_numbers(user_id)

    daily_results = get_daily_results(user_id)

    best_correct_daily_run = get_best_correct_daily_streak(
        daily_results
    )

    best_daily_streak = get_best_daily_streak(daily_attempt_numbers)

    daily_attempts = len(daily_attempt_numbers)

    recent_dailies = daily_results[-20:]

    recent_daily_accuracy = (
        round(
            sum(1 for result in recent_dailies if result.correct)
            / len(recent_dailies) * 100
        )
        if recent_dailies else 0
    )

    weekend_warrior = has_complete_daily_weekend(daily_numbers)
    weekday_warrior = has_complete_daily_workweek(daily_numbers)

    completed_weekends = get_complete_daily_weekend_count(
        daily_numbers
    )

    completed_workweeks = get_complete_daily_workweek_count(
        daily_numbers
    )

    visited_species = get_visited_species_count(user_id)

    visited_biomes = get_visited_biome_count(user_id)


    earned = set()


    def award(badge_name):

        if badge_name in earned:
            return

        if has_badge(
            user_id,
            badge_name
        ):
            return

        award_badge(
            user_id,
            badge_name
        )

        earned.add(badge_name)


    if games >= 1:

        award("First Steps")


    for days, badge in STREAK_BADGES.items():

        if best_streak >= days:

            award(badge)


    if best_streak >= 10:

        award("Perfect Ten")


    if best_streak >= 20:

        award("Untouchable")


    if best_streak >= 50:

        award("Immortal")


    if best_streak >= 100:

        award("Streak Legend")


    if game_days >= 7:

        award("Regular Player")


    if game_days >= 30:

        award("Dedicated")


    if best_daily_streak >= 3:

        award("Daily Spark")


    if best_daily_streak >= 7:

        award("Daily Flame")


    if best_daily_streak >= 14:

        award("Daily Dynamo")


    if best_daily_streak >= 30:

        award("Daily Legend")


    if len(daily_numbers) >= 30:

        award("Calendar Keeper")


    if len(daily_numbers) >= 100:

        award("Daily Devotee")


    if daily_attempts >= 10:

        award("Daily Regular")


    if daily_attempts >= 50:

        award("Daily Historian")


    if daily_attempts >= 100:

        award("Daily Marathon")


    if best_correct_daily_run >= 7:

        award("Daily Perfection")


    if best_correct_daily_run >= 30:

        award("Daily Sage")


    if (
        daily_attempts >= 20
        and recent_daily_accuracy >= 80
    ):

        award("Daily Sharp")


    if weekend_warrior:

        award("Weekend Warrior")


    if weekday_warrior:

        award("Weekday Warrior")


    if completed_weekends >= 4:

        award("Weekend Regular")


    if completed_weekends >= 12:

        award("Weekend Legend")


    if completed_workweeks >= 4:

        award("Workweek Regular")


    if completed_workweeks >= 12:

        award("Workweek Legend")


    if visited_species >= 10:

        award("Trailblazer")


    if visited_species >= 25:

        award("Globetrotter")


    if visited_species >= 40:

        award("Field Researcher")


    if total_species and visited_species >= total_species:

        award("Atlas")


    if progress.score >= 100:

        award("Century Club")


    if progress.score >= 500:

        award("XP Legend")


    if progress.score >= 1000:

        award("XP Titan")


    if games >= 50:

        award("Marathon")


    if games >= 100:

        award("Veteran")


    if discovered >= 25:

        award("Collector")


    if discovered >= 40:

        award("Field Guide")


    if discovered >= 45:

        award("Naturalist")


    if has_comeback_win(user_id):

        award("Comeback Kid")


    if has_comeback_win(user_id, 5):

        award("Comeback King")


    if visited_biomes >= 5:

        award("Biome Tourist")


    if games >= 25 and get_recent_accuracy(user_id, 25) >= 90:

        award("Sharpshooter")


    if best_streak >= 20:

        award("Perfectionist")


    if best_streak >= 50:

        award("Flawless")


    if correct >= 50:

        award("Trivia Master")


    if correct >= 100:

        award("Answer Centurion")


    if games + daily_attempts >= 500:

        award("Quiz Veteran")


    if games >= 10 and get_recent_accuracy(user_id, 10) >= 80:

        award("Sharp Eye")


    if discovered >= 10:

        award("Species Seeker")


    completionist = bool(
        total_species and discovered >= total_species
    )

    if completionist:

        award("Completionist")

    else:

        remove_badge(user_id, "Completionist")


    biomes = get_biomes(user_id)

    completed_biomes = sum(
        1
        for biome in biomes
        if biome.total and biome.completed >= biome.total
    )

    BIOME_BADGES = {
        "Desert": "Desert Dweller",
        "Forest": "Forest Friend",
        "Freshwater": "Freshwater Guardian",
        "Grassland": "Grassland Explorer",
        "Ocean": "Ocean Protector",
        "Mountains": "Mountain Wanderer",
        "Coastal": "Coastal Custodian"
    }

    for biome in biomes:

        if biome.total and biome.completed >= biome.total:

            badge_name = BIOME_BADGES.get(biome.biome)

            if badge_name:

                award(badge_name)


    if correct_by_status.get("VU", 0) >= 25:

        award("Vulnerable Voice")


    if correct_by_status.get("EN", 0) >= 25:

        award("Endangered Ally")


    if correct_by_status.get("CR", 0) >= 25:

        award("Critically Endangered Champion")


    if correct_by_status.get("NT", 0) >= 25:

        award("Near Threatened Ally")


    if correct_comparisons.get("LC", 0) >= 25:

        award("Least Concern Guardian")


    if level >= 5:

        award("Rising Star")


    if level >= 10:

        award("Ascendant")


    if completed_biomes >= 3:

        award("Biome Explorer")


    if biomes and completed_biomes >= len(biomes):

        award("Biome Champion")


    if completed_biomes >= 1:

        award("Biome Master")

    else:

        remove_badge(user_id, "Biome Master")


    if games >= 5:

        award("Game Initiate")


    if games >= 20:

        award("Game Enthusiast")


    if games >= 250:

        award("Game Addict")


    if games >= 1000:

        award("Game Immortal")


    if correct >= 25:

        award("Correct Starter")


    if correct >= 250:

        award("Correct Veteran")


    if correct >= 500:

        award("Correct Sage")


    if correct >= 1000:

        award("Correct Immortal")


    if correct_by_status.get("VU", 0) >= 10:

        award("Vulnerable Veteran")


    if correct_by_status.get("EN", 0) >= 10:

        award("Endangered Veteran")


    if correct_by_status.get("CR", 0) >= 10:

        award("Critical Veteran")


    if correct_by_status.get("NT", 0) >= 10:

        award("Near Threatened Veteran")


    if correct_comparisons.get("LC", 0) >= 10:

        award("Least Concern Aware")


    if visited_biomes >= 3:

        award("Biome Nomad")


    if level >= 3:

        award("Level Apprentice")


    if level >= 8:

        award("Level Master")


    if level >= 11:

        award("Level Legend")


    if level >= 15:

        award("Level Voyager")


    if level >= 20:

        award("Level Veteran")


    if level >= 25:

        award("Level Elite")


    if level >= 30:

        award("Level Champion")


    if level >= 40:

        award("Level Paragon")


    if level >= 50:

        award("Level Mythic")


    if level >= 60:

        award("Level Ascendant")


    if level >= 70:

        award("Level Celestial")


    if level >= 80:

        award("Level Apex")


    if level >= 90:

        award("Level Immortal")


    if level >= 100:

        award("Level Centurion")


    if progress.score >= 2500:

        award("XP Ascendant")


    if discovered >= 5:

        award("Discovery Starter")


    if visited_species >= 5:

        award("Visit Starter")


    if completed_weekends >= 1:

        award("Weekend Starter")


    if completed_workweeks >= 1:

        award("Workweek Starter")


    earned_count = len(get_user_badges(user_id))

    if earned_count >= 20:

        award("Badge Collector")


    if earned_count >= 40:

        award("Badge Curator")


    return earned



def get_badge_details(badge_names):
    """Return catalog entries for the given badge names, in display order."""

    names = set(badge_names)

    return [
        badge
        for badge in BADGE_CATALOG
        if badge["name"] in names
    ]


def get_badge_overview(user_id):

    earned = {
        row.badge_name
        for row in get_user_badges(user_id)
    }


    return [
        {
            **badge,
            "category": BADGE_CATEGORY_BY_NAME.get(
                badge["name"],
                "Other"
            ),
            "earned": badge["name"] in earned
        }
        for badge in BADGE_CATALOG
    ]


def get_badge_overview_by_category(user_id):

    overview = get_badge_overview(user_id)

    categories = []

    for category in BADGE_CATEGORY_ORDER:

        items = [
            badge
            for badge in overview
            if badge["category"] == category
        ]

        if not items:
            continue

        categories.append({
            "name": category,
            "badges": items,
            "earned": sum(1 for badge in items if badge["earned"]),
            "total": len(items)
        })

    return categories


def get_badge_preview(user_id):

    overview = {
        badge["name"]: badge
        for badge in get_badge_overview(user_id)
    }

    return [
        overview[name]
        for name in BADGE_PREVIEW_ORDER
        if name in overview
    ]
