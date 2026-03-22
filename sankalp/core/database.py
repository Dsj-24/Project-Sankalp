"""Database connection and session management."""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from sankalp.config import get_settings

settings = get_settings()

# We use SQLite by default for zero-config deployment, 
# but this is 100% compatible with PostgreSQL via URL change.
# e.g., SQLALCHEMY_DATABASE_URL = "postgresql://user:password@postgresserver/db"
SQLALCHEMY_DATABASE_URL = f"sqlite:///{settings.data_dir}/sankalp.db"

# Ensure data directory exists
settings.data_dir.mkdir(parents=True, exist_ok=True)

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, 
    connect_args={"check_same_thread": False} if "sqlite" in SQLALCHEMY_DATABASE_URL else {}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    """Dependency for FastAPI yields a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
