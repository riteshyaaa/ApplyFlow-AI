from alembic import context
from sqlalchemy import create_engine

from backend.app.core.config import get_settings
from backend.app.database.models import Base
from backend.app.database import workflow_models  # Register migration metadata.
from backend.app.database import processing_models  # Register versioned processing metadata.
from backend.app.database import productivity_models  # Register owner-scoped Phase 5 metadata.

config = context.config
target_metadata = Base.metadata


def run():
    # URL is passed as a SQLAlchemy URL object; never put credentials in ini/logs.
    engine = create_engine(get_settings().sqlalchemy_url, hide_parameters=True)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run()
