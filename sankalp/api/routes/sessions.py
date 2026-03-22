"""Session management endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter

from sankalp.api.schemas import (
    EventBatch,
    SessionCreate,
    SessionResponse,
)

router = APIRouter(prefix="/api/v1/sessions", tags=["sessions"])

from sqlalchemy.orm import Session
from fastapi import Depends, HTTPException
from sankalp.core.database import get_db
from sankalp.core.models import Session as DBSession, Event as DBEvent


@router.post("", response_model=SessionResponse)
def create_session(body: SessionCreate, db: Session = Depends(get_db)) -> SessionResponse:
    """Create a new game session."""
    sid = str(uuid.uuid4())
    db_session = DBSession(
        id=sid,
        player_id=body.player_id,
        age=body.age,
        gender=body.gender,
        handedness=body.handedness,
        difficulty=body.difficulty,
        diagnosis_label=body.diagnosis_label,
        medication=body.medication
    )
    db.add(db_session)
    db.commit()
    db.refresh(db_session)

    return SessionResponse(
        session_id=sid,
        player_id=body.player_id,
        created_at=db_session.created_at.isoformat()
    )


@router.post("/{session_id}/events")
def append_events(session_id: str, body: EventBatch, db: Session = Depends(get_db)) -> dict:
    """Batch-append events to a session."""
    db_sess = db.query(DBSession).filter(DBSession.id == session_id).first()
    if not db_sess:
        raise HTTPException(status_code=404, detail="Session not found")

    db_events = []
    for evt in body.events:
        db_events.append(DBEvent(
            session_id=session_id,
            game_id=evt.game_type,
            event_type=evt.event_type,
            timestamp_ms=evt.timestamp_ms,
            event_value=evt.event_value
        ))
    db.add_all(db_events)
    db.commit()

    return {
        "session_id": session_id,
        "events_added": len(body.events)
    }


@router.post("/{session_id}/complete")
def complete_session(session_id: str, db: Session = Depends(get_db)) -> dict:
    """Mark a session as complete."""
    db_sess = db.query(DBSession).filter(DBSession.id == session_id).first()
    if not db_sess:
        raise HTTPException(status_code=404, detail="Session not found")

    db_sess.completed = True
    db_sess.completed_at = datetime.utcnow()
    db.commit()

    return {
        "session_id": session_id,
        "status": "completed"
    }


@router.get("/{session_id}")
def get_session(session_id: str, db: Session = Depends(get_db)) -> dict:
    """Get session details."""
    db_sess = db.query(DBSession).filter(DBSession.id == session_id).first()
    if not db_sess:
        raise HTTPException(status_code=404, detail="Session not found")

    return {
        "session_id": db_sess.id,
        "player_id": db_sess.player_id,
        "completed": db_sess.completed
    }
