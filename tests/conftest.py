import os

# Unit tests do not touch the database. Provide harmless defaults so importing
# the application package does not require a local .env file in CI.
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("SECRET_KEY", "test-secret")
