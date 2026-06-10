from collections.abc import Generator
from time import sleep

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


postgres_engine = create_engine(
    settings.postgres_database_url,
    pool_pre_ping=True,
)

PostgresSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=postgres_engine,
)


class Base(DeclarativeBase):
    pass


def get_postgres_db() -> Generator[Session, None, None]:
    db = PostgresSessionLocal()

    try:
        yield db
    finally:
        db.close()


def create_postgres_tables() -> None:
    from app import models

    last_error: OperationalError | None = None

    for attempt in range(1, 11):
        try:
            Base.metadata.create_all(bind=postgres_engine)
            return
        except OperationalError as error:
            last_error = error

            if attempt == 10:
                break

            sleep(3)

    if last_error is not None:
        raise last_error


def check_postgres_connection() -> None:
    with postgres_engine.connect() as connection:
        connection.execute(text("SELECT 1"))
