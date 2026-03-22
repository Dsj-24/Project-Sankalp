"""Reports endpoint — get risk reports for sessions."""

from __future__ import annotations

from fastapi import APIRouter

from sankalp.core.risk import DISCLAIMER

router = APIRouter(prefix="/api/v1/reports", tags=["reports"])


@router.get("/{session_id}")
def get_report(session_id: str) -> dict:
    """Get a risk report for a session.

    In Phase 2+ this will pull from the database.  For now it returns
    a placeholder structure.
    """
    # Import the sessions store from the sessions route module
    from sankalp.api.routes.sessions import _sessions, _events

    if session_id not in _sessions:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Session not found")

    session = _sessions[session_id]
    events = _events.get(session_id, [])

    return {
        "session_id": session_id,
        "player_id": session.get("player_id"),
        "total_events": len(events),
        "completed": session.get("completed", False),
        "disclaimer": DISCLAIMER,
        "note": (
            "Full risk report requires model inference. "
            "Use POST /api/v1/inference/predict with session features."
        ),
    }
