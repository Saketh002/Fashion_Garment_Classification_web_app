import os
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./fashion.db")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {},
)

# SQLite disables foreign-key enforcement by default — turn it on per connection
if "sqlite" in DATABASE_URL:
    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def run_migrations() -> None:
    """Add columns that exist in the ORM model but are missing from the live DB."""
    if "sqlite" not in DATABASE_URL:
        return
    with engine.connect() as conn:
        existing = {row[1] for row in conn.execute(text("PRAGMA table_info(garment_attributes)"))}
        if "embedding" not in existing:
            conn.execute(text("ALTER TABLE garment_attributes ADD COLUMN embedding TEXT"))
            conn.commit()
