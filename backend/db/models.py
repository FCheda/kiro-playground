from datetime import datetime

from sqlalchemy import BigInteger, DateTime, JSON, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class FileIndex(Base):
    __tablename__ = "file_index"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    filename: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=True)
    upload_timestamp: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    processed: Mapped[str] = mapped_column(String(16), default="false", nullable=False)
    metadata_json: Mapped[dict] = mapped_column(
        "metadata_json", JSON, default=dict, nullable=True
    )
