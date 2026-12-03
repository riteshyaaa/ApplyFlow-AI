"""Explicit development-only migrations; never use from publishing/startup."""
import os

from alembic import command
from alembic.config import Config


def migrate():
    if os.environ.get("REPLIT_DEPLOYMENT") == "1" or os.environ.get("APP_ENVIRONMENT") == "production":
        raise RuntimeError("Production schema changes must be applied through Replit Publish.")
    command.upgrade(Config("backend/alembic.ini"), "head")


if __name__ == "__main__":
    migrate()
