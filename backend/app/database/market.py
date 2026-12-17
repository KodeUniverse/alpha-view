from sqlalchemy import (
    Column,
    Date,
    Float,
    ForeignKey,
    Integer,
    Table,
    Text,
    UniqueConstraint,
)

from app.database.base import metadata

market_proxy = Table(
    "MarketProxy",
    metadata,
    Column("Id", Integer, primary_key=True, autoincrement=True),
    Column("ProxyName", Text, nullable=False, unique=True),
    Column("SourceUrl", Text),
)

market_weight = Table(
    "MarketWeight",
    metadata,
    Column("Id", Integer, primary_key=True, autoincrement=True),
    Column(
        "ProxyId",
        Integer,
        ForeignKey("MarketProxy.Id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("Ticker", Text, nullable=False),
    Column("Weight", Float, nullable=False),
    Column("SnapshotDate", Date, nullable=False),
    UniqueConstraint("ProxyId", "Ticker"),
)
