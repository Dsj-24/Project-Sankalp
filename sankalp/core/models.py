"""SQLAlchemy ORM models."""

from sqlalchemy import Column, String, Integer, Float, Boolean, ForeignKey, DateTime, JSON
from sqlalchemy.orm import relationship
from datetime import datetime

from sankalp.core.database import Base

class Session(Base):
    __tablename__ = "sessions"

    id = Column(String, primary_key=True, index=True)
    player_id = Column(String, index=True)
    age = Column(Integer)
    gender = Column(String)
    handedness = Column(String)
    difficulty = Column(String)
    diagnosis_label = Column(String, default="Unknown")
    medication = Column(String, default="None")
    
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    completed = Column(Boolean, default=False)

    events = relationship("Event", back_populates="session", cascade="all, delete-orphan")


class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("sessions.id"))
    game_id = Column(String, index=True)
    event_type = Column(String, index=True)
    timestamp_ms = Column(Integer)
    
    # Coordinates
    gaze_x = Column(Float, nullable=True)
    gaze_y = Column(Float, nullable=True)
    mouse_x = Column(Float, nullable=True)
    mouse_y = Column(Float, nullable=True)
    confidence = Column(Float, nullable=True)
    
    # Flexible JSON payload for specific event data
    event_value = Column(JSON, nullable=True)
    
    # State tracking
    score_total = Column(Integer, nullable=True)
    rockets_hit_total = Column(Integer, nullable=True)

    session = relationship("Session", back_populates="events")
