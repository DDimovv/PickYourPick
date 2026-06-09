from sqlalchemy.orm import Mapped, mapped_column

from app.core.postgres_database import Base


class Hero(Base):
    __tablename__ = "heroes"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        unique=True,
        index=True,
        nullable=False,
    )

    opendota_hero_id: Mapped[int | None] = mapped_column(
        unique=True,
        index=True,
        nullable=True,
    )

    primary_attribute: Mapped[str | None] = mapped_column(
        nullable=True,
    )

    attack_type: Mapped[str | None] = mapped_column(
        nullable=True,
    )

    roles: Mapped[str | None] = mapped_column(
        nullable=True,
    )