"""Миграции исходной схемы редактора."""
from alembic import context

from app import models  # noqa: F401
from app.db import DATABASE_URL, Base, engine


def run_migrations(connection):
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    context.configure(url=DATABASE_URL, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
elif connection := context.config.attributes.get("connection"):
    run_migrations(connection)
else:
    with engine.connect() as connection:
        run_migrations(connection)
