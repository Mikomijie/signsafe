"""SignSafe database: the tables, and how we open a connection."""

from datetime import datetime, timezone

from sqlmodel import Field, Session, SQLModel, create_engine

from config import DATABASE_URL

# SQLite needs this one extra setting to work with FastAPI
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)


def now() -> datetime:
    return datetime.now(timezone.utc)


class User(SQLModel, table=True):
    """One person who signed up."""
    id: int | None = Field(default=None, primary_key=True)
    name: str
    email: str = Field(unique=True, index=True)
    password_hash: str  # never the real password
    created_at: datetime = Field(default_factory=now)


class Document(SQLModel, table=True):
    """One analysed document, belonging to one user."""
    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    analysis_id: str = Field(index=True)
    title: str
    result_json: str  # the clauses and risks, saved as text
    created_at: datetime = Field(default_factory=now)


def create_tables() -> None:
    """Make any table that doesn't exist yet."""
    SQLModel.metadata.create_all(engine)


def get_session():
    """Give each request its own database session, then close it."""
    with Session(engine) as session:
        yield session