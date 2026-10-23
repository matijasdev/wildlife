from sqlalchemy import create_engine, MetaData, text

from app.config import Config


engine = create_engine(
    Config.DATABASE_URL,
    pool_pre_ping=True
)


metadata = MetaData()


# Columns added after the first release. ``metadata.create_all`` only
# creates missing tables, so columns introduced later are added here.
# Every statement is idempotent and non-destructive (nullable additions
# only), so it is safe to run on every startup.
SCHEMA_COLUMNS = {
    "species": {
        "about": "TEXT",
    },
    "users": {
        "is_guest": "INTEGER NOT NULL DEFAULT 0",
        "avatar": "VARCHAR(120)",
        "border": "VARCHAR(40)",
    },
}


def ensure_schema():
    """Add any columns introduced after a table was first created."""

    with engine.begin() as connection:

        for table, columns in SCHEMA_COLUMNS.items():

            for name, column_type in columns.items():

                connection.execute(
                    text(
                        f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS "
                        f"{name} {column_type}"
                    )
                )
