from sqlalchemy import (
    Table,
    Column,
    Integer,
    String,
    Text,
    Float,
    DateTime,
    ForeignKey,
    UniqueConstraint
)

from datetime import datetime

from app.database import metadata




users = Table(
    "users",
    metadata,

    Column(
        "id",
        Integer,
        primary_key=True
    ),

    Column(
        "username",
        String(50),
        unique=True,
        nullable=False
    ),

    Column(
        "password_hash",
        String(255),
        nullable=False
    ),

    Column(
        "created_at",
        DateTime,
        default=datetime.utcnow
    ),

    Column(
        "is_guest",
        Integer,
        nullable=False,
        default=0
    ),

    Column(
        "avatar",
        String(120)
    ),

    Column(
        "border",
        String(40)
    )
)



species = Table(
    "species",
    metadata,

    Column(
        "id",
        Integer,
        primary_key=True
    ),

    Column(
        "name",
        String(100),
        nullable=False
    ),

    Column(
        "scientific_name",
        String(150),
        nullable=False
    ),

    Column(
        "status",
        String(3),
        nullable=False
    ),

    Column(
        "biome",
        String(50),
        nullable=False
    ),

    Column(
        "image",
        String(255)
    ),

    Column(
        "description",
        Text
    ),

    Column(
        "threats",
        Text
    ),

    Column(
        "habitat",
        Text
    ),

    Column(
        "conservation",
        Text
    ),

    Column(
        "population",
        String(255)
    ),

    Column(
        "region",
        String(255)
    ),

    Column(
        "fun_fact",
        Text
    ),

    Column(
        "about",
        Text
    ),

    Column(
        "classification",
        String(120)
    ),

    Column(
        "diet",
        String(120)
    ),

    Column(
        "lifespan",
        String(60)
    ),

    Column(
        "size",
        String(120)
    ),
)



user_progress = Table(
    "user_progress",
    metadata,

    Column(
        "id",
        Integer,
        primary_key=True
    ),

    Column(
        "user_id",
        Integer,
        ForeignKey(
            "users.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        unique=True
    ),

    Column(
        "score",
        Integer,
        nullable=False,
        default=0
    ),

    Column(
        "current_streak",
        Integer,
        nullable=False,
        default=0
    ),

    Column(
        "best_streak",
        Integer,
        nullable=False,
        default=0
    )
)


biome_progress = Table(
    "biome_progress",
    metadata,

    Column(
        "id",
        Integer,
        primary_key=True
    ),

    Column(
        "user_id",
        Integer,
        ForeignKey(
            "users.id",
            ondelete="CASCADE"
        ),
        nullable=False
    ),

    Column(
        "biome",
        String(50),
        nullable=False
    ),

    Column(
        "completed",
        Integer,
        nullable=False,
        default=0
    ),

    Column(
        "total",
        Integer,
        nullable=False,
        default=10
    ),

    UniqueConstraint(
        "user_id",
        "biome"
    )
)

badges = Table(
    "badges",
    metadata,

    Column(
        "id",
        Integer,
        primary_key=True
    ),

    Column(
        "user_id",
        Integer,
        ForeignKey(
            "users.id",
            ondelete="CASCADE"
        ),
        nullable=False
    ),

    Column(
        "badge_name",
        String(100),
        nullable=False
    )
)


game_history = Table(
    "game_history",
    metadata,

    Column(
        "id",
        Integer,
        primary_key=True
    ),

    Column(
        "user_id",
        ForeignKey("users.id")
    ),

    Column(
        "species_one",
        ForeignKey("species.id")
    ),

    Column(
        "species_two",
        ForeignKey("species.id")
    ),

    Column(
        "chosen",
        ForeignKey("species.id")
    ),

    Column(
        "correct",
        Integer
    ),

    Column(
        "created_at",
        DateTime,
        default=datetime.utcnow
    )
)


daily_history = Table(
    "daily_history",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("daily_number", Integer, nullable=False),
    Column("species_one", ForeignKey("species.id")),
    Column("species_two", ForeignKey("species.id")),
    Column("chosen", ForeignKey("species.id")),
    Column("correct", Integer, nullable=False),
    UniqueConstraint("user_id", "daily_number")
)


species_visits = Table(
    "species_visits",
    metadata,

    Column(
        "id",
        Integer,
        primary_key=True
    ),

    Column(
        "user_id",
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    ),

    Column(
        "species_id",
        Integer,
        ForeignKey("species.id", ondelete="CASCADE"),
        nullable=False
    ),

    Column(
        "visited_at",
        DateTime,
        default=datetime.utcnow,
        nullable=False
    ),

    UniqueConstraint(
        "user_id",
        "species_id",
        name="uq_species_visit"
    )
)


species_locations = Table(
    "species_locations",
    metadata,

    Column(
        "id",
        Integer,
        primary_key=True
    ),

    Column(
        "species_id",
        Integer,
        ForeignKey(
            "species.id",
            ondelete="CASCADE"
        ),
        nullable=False
    ),

    Column(
        "label",
        String(100),
        nullable=False
    ),

    Column(
        "lat",
        Float,
        nullable=False
    ),

    Column(
        "lng",
        Float,
        nullable=False
    )
)


# Task claims record which daily and weekly task rewards a user has already
# collected. Tasks are derived from existing history, so only the claim
# itself needs storing. ``period`` is the day (``YYYY-MM-DD``) for daily
# tasks or the ISO week (``YYYY-Www``) for weekly tasks.
task_claims = Table(
    "task_claims",
    metadata,

    Column(
        "id",
        Integer,
        primary_key=True
    ),

    Column(
        "user_id",
        Integer,
        ForeignKey(
            "users.id",
            ondelete="CASCADE"
        ),
        nullable=False
    ),

    Column(
        "task_key",
        String(60),
        nullable=False
    ),

    Column(
        "period",
        String(20),
        nullable=False
    ),

    Column(
        "created_at",
        DateTime,
        default=datetime.utcnow
    ),

    UniqueConstraint(
        "user_id",
        "task_key",
        "period",
        name="uq_task_claim"
    )
)