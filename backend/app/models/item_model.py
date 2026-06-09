from sqlalchemy.orm import Mapped, mapped_column

from app.core.postgres_database import Base

class Item(Base):
    __tablename__ = "items"

    id: Mappped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    name: Mappped[str] = mappped_column(
        unique=True,
        index=True,
        nullable=False,
    )

    opendota_item_id: Mapped[int | None] = mappped_column(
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