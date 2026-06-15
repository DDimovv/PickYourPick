from sqlalchemy.orm import Mapped, mapped_column

from app.core.postgres_database import Base


class Item(Base):
    __tablename__ = "items"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        unique=True,
        index=True,
        nullable=False,
    )

    opendota_item_id: Mapped[int | None] = mapped_column(
        unique=True,
        index=True,
        nullable=True,
    )

    category: Mapped[str | None] = mapped_column(
        nullable=True,
    )

    cost: Mapped[int | None] = mapped_column(
        nullable=True,
    )
