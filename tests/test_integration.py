"""Интеграционные тесты на временном экземпляре PostgreSQL 16."""
from pathlib import Path
import os

import pytest
from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from testcontainers.postgres import PostgresContainer


@pytest.fixture(scope="module")
def postgres_url():
    external_url = os.getenv("LAB4_TEST_DATABASE_URL")
    if external_url:
        yield external_url
    else:
        with PostgresContainer("postgres:16-alpine", driver="psycopg") as postgres:
            yield postgres.get_connection_url()


@pytest.fixture(scope="module")
def migrated_db(postgres_url):
    engine = create_engine(postgres_url)
    try:
        config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        with engine.begin() as connection:
            if inspect(connection).get_table_names():
                pytest.fail("Для проверки начальной миграции нужна пустая тестовая БД")
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        yield engine
    finally:
        engine.dispose()


def test_migration_creates_expected_schema(migrated_db):
    with migrated_db.connect() as connection:
        assert MigrationContext.configure(connection).get_current_revision() == "lab3_initial"
        assert {
            "projects", "diagrams", "participants", "fragments", "messages",
        } <= set(inspect(connection).get_table_names())
        assert any(
            item["name"] == "uq_participant_name"
            for item in inspect(connection).get_unique_constraints("participants")
        )


def test_postgresql_cascades_project_deletion(migrated_db):
    with migrated_db.begin() as connection:
        project = connection.execute(
            text("INSERT INTO projects (name, versions) VALUES ('cascade', '[]') RETURNING id")
        ).scalar_one()
        diagram = connection.execute(text(
            "INSERT INTO diagrams (project_id, name, updated_at) VALUES (:p, 'cascade', now()) RETURNING id"
        ), {"p": project}).scalar_one()
        participant = connection.execute(text(
            "INSERT INTO participants (diagram_id, name, type, position) VALUES (:d, 'A', 'actor', 0) RETURNING id"
        ), {"d": diagram}).scalar_one()
        connection.execute(text(
            "INSERT INTO messages (diagram_id, source_id, target_id, operand_no, label, type, seq_order) "
            "VALUES (:d, :p, :p, 0, 'ping', 'sync', 0)"
        ), {"d": diagram, "p": participant})
        connection.execute(text("DELETE FROM projects WHERE id=:p"), {"p": project})
        assert connection.execute(text("SELECT count(*) FROM diagrams WHERE id=:d"), {"d": diagram}).scalar_one() == 0
        assert connection.execute(
            text("SELECT count(*) FROM participants WHERE diagram_id=:d"), {"d": diagram}
        ).scalar_one() == 0
        assert connection.execute(text("SELECT count(*) FROM messages WHERE diagram_id=:d"), {"d": diagram}).scalar_one() == 0


def test_failed_foreign_key_rolls_back_whole_transaction(migrated_db):
    name = "transaction-rollback"
    with pytest.raises(IntegrityError) as failure:
        with migrated_db.begin() as connection:
            connection.execute(text("INSERT INTO projects (name, versions) VALUES (:name, '[]')"), {"name": name})
            connection.execute(text("INSERT INTO diagrams (project_id, name, updated_at) VALUES (-1, 'bad', now())"))
    assert failure.value.orig.sqlstate == "23503"
    with migrated_db.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM projects WHERE name=:name"), {"name": name}).scalar_one() == 0
