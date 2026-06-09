from collections.abc import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase,Session, sessionmaker

from app.core.config import settings


postgres_engine = create_engine(
    settings.postgres_database_url,
)

PostgresSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=postgres_engine,
)

class Base(DeclarativeBase):
    pass

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


postgres_engine = create_engine(
    settings.postgres_database_url,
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

    Base.metadata.create_all(bind=postgres_engine)