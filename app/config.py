import os

from dotenv import load_dotenv


load_dotenv()


class Config:
    DEFAULT_SECRET_KEY = "development-key"

    SECRET_KEY = os.environ.get(
        "SECRET_KEY",
        DEFAULT_SECRET_KEY
    )

    DATABASE_URL = os.environ.get("DATABASE_URL")

    IUCN_API_KEY = os.environ.get(
        "IUCN_API_KEY"
    )
    
    WTF_CSRF_ENABLED = True