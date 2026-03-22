"""Feature aggregation — per-session statistical features from event logs.

Extracted and type-hinted from the original ``aggregate_features()`` in
``train_neuroformer.py``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


def _safe_read(path: str | Path) -> pd.DataFrame:
    """Read an Excel file, returning empty DataFrame on failure."""
    try:
        return pd.read_excel(path)
    except Exception:
        return pd.DataFrame()


def aggregate_features(
    attention_path: str | Path,
    reaction_path: str | Path,
    memory_path: str | Path,
    session_metadata_path: str | Path,
    buzz_wire_path: str | Path | None = None,
    output_path: str | Path = "features_per_session.xlsx",
) -> pd.DataFrame:
    """Aggregate per-event game logs into per-session features.

    Reads Excel files for each game type and session metadata, then
    computes statistical features per session suitable for Neuroformer
    input.

    Args:
        attention_path: Path to Space Ranger attention log.
        reaction_path: Path to Whack-a-Rat reaction time log.
        memory_path: Path to Treasure Trail memory log.
        session_metadata_path: Path to session metadata.
        buzz_wire_path: Optional path to Buzz Wire log.
        output_path: Where to save the aggregated features.

    Returns:
        DataFrame with one row per session, containing aggregated features.
    """
    att = _safe_read(attention_path)
    rt = _safe_read(reaction_path)
    mem = _safe_read(memory_path)
    bw = _safe_read(buzz_wire_path) if buzz_wire_path else pd.DataFrame()
    meta = _safe_read(session_metadata_path)

    features: list[dict[str, Any]] = []

    # Collect all session IDs across game logs
    session_ids: set[str] = set()
    for df in [att, rt, mem, bw]:
        if "session_id" in df.columns:
            session_ids.update(df["session_id"].dropna().astype(str).tolist())

    for sid in session_ids:
        row: dict[str, Any] = {"session_id": sid}

        # Metadata
        if not meta.empty and "session_id" in meta.columns:
            m = meta[meta["session_id"].astype(str) == sid]
            if not m.empty:
                last = m.iloc[-1]
                for col in [
                    "player_id", "age", "gender", "handedness",
                    "diagnosis_label", "medication",
                ]:
                    if col in last:
                        row[col] = last[col]

        # Attention features (Space Ranger)
        if not att.empty:
            a_s = att[att["session_id"].astype(str) == sid]
            if not a_s.empty:
                if "score_total" in a_s.columns:
                    row["attention_final_score"] = a_s["score_total"].iloc[-1]
                    row["attention_score_mean"] = a_s["score_total"].mean()
                if "rockets_hit_total" in a_s.columns:
                    row["rockets_hit_final"] = a_s["rockets_hit_total"].iloc[-1]

        # Reaction time features (Whack-a-Rat)
        if not rt.empty:
            r_s = rt[rt["session_id"].astype(str) == sid]
            if not r_s.empty and "reaction_time_ms" in r_s.columns:
                rt_valid = r_s["reaction_time_ms"].dropna()
                if not rt_valid.empty:
                    row["rt_mean_ms"] = rt_valid.mean()
                    row["rt_std_ms"] = rt_valid.std()
                if "whacked" in r_s.columns:
                    total_spawns = len(r_s)
                    total_hits = r_s["whacked"].sum()
                    row["rt_hit_rate"] = (
                        total_hits / total_spawns if total_spawns > 0 else np.nan
                    )
                if "rats_missed_total" in r_s.columns:
                    row["rt_missed_final"] = r_s["rats_missed_total"].iloc[-1]

        # Memory features (Treasure Trail)
        if not mem.empty:
            m_s = mem[mem["session_id"].astype(str) == sid]
            if not m_s.empty:
                if "correct" in m_s.columns:
                    row["memory_accuracy"] = m_s["correct"].mean()
                if "reaction_time_ms" in m_s.columns:
                    rt_mem_valid = m_s["reaction_time_ms"].dropna()
                    if not rt_mem_valid.empty:
                        row["memory_rt_mean_ms"] = rt_mem_valid.mean()

        # Buzz Wire features
        if not bw.empty:
            b_s = bw[bw["session_id"].astype(str) == sid]
            if not b_s.empty:
                if "steadiness_index" in b_s.columns:
                    row["bw_steadiness_final"] = b_s["steadiness_index"].iloc[-1]
                    row["bw_steadiness_mean"] = b_s["steadiness_index"].mean()
                if "hits_total" in b_s.columns:
                    row["bw_hits_final"] = b_s["hits_total"].iloc[-1]
                if "elapsed_ms" in b_s.columns:
                    elapsed_valid = b_s["elapsed_ms"].dropna()
                    if not elapsed_valid.empty:
                        row["bw_time_ms"] = elapsed_valid.max()

        features.append(row)

    if not features:
        print("No features generated – check input paths.")
        return pd.DataFrame()

    feat_df = pd.DataFrame(features)
    feat_df.to_excel(output_path, index=False)
    print(f"Features written to {output_path}")
    return feat_df

def extract_single_session_features(session_id: str, db) -> dict:
    """Extract features for a single session directly from the SQLite DB."""
    import json
    from sankalp.core.models import DBSession, DBEvent
    
    sess = db.query(DBSession).filter(DBSession.id == session_id).first()
    if not sess:
        return {}
        
    row = {
        "session_id": sess.id,
        "player_id": sess.player_id,
        "age": sess.age,
        "gender": sess.gender,
        "handedness": sess.handedness,
        "difficulty": sess.difficulty,
        "diagnosis_label": sess.diagnosis_label,
        "medication": sess.medication,
    }
    
    events = db.query(DBEvent).filter(DBEvent.session_id == session_id).all()
    
    sr_events = [e for e in events if e.game_type == "space_ranger"]
    war_events = [e for e in events if e.game_type == "whack_a_rat"]
    bw_events = [e for e in events if e.game_type == "buzz_wire"]
    pr_events = [e for e in events if e.game_type == "pattern_recall"]
    
    if sr_events:
        scores = []
        for e in sr_events:
            val = json.loads(e.event_value)
            if 'score_total' in val:
                scores.append(val['score_total'])
        if scores:
            row['attention_final_score'] = scores[-1]
            
    if war_events:
        rts = []
        hits = 0
        misses = 0
        for e in war_events:
            val = json.loads(e.event_value)
            if e.event_type == 'hit':
                hits += 1
                if 'rt' in val and val['rt']: rts.append(val['rt'])
            elif e.event_type == 'miss':
                misses += 1
        if rts:
            row['rt_mean_ms'] = np.mean(rts)
            row['rt_std_ms'] = np.std(rts)
        total = hits + misses
        row['rt_hit_rate'] = hits / total if total > 0 else 0
        
    if bw_events:
        for e in bw_events:
            val = json.loads(e.event_value)
            if e.event_type == 'game_over':
                row['bw_time_ms'] = val.get('total_time_ms', 0)
                row['bw_hits_final'] = val.get('mistakes', 0)
                
    if pr_events:
        rts = []
        correct = 0
        wrong = 0
        final_level = 0
        for e in pr_events:
            val = json.loads(e.event_value)
            if e.event_type == 'correct_pick':
                correct += 1
                if 'rt' in val and val['rt']: rts.append(val['rt'])
            elif e.event_type == 'wrong_pick':
                wrong += 1
                if 'rt' in val and val['rt']: rts.append(val['rt'])
            elif e.event_type == 'game_over':
                final_level = val.get('final_level', 0)
        if rts:
            row['pr_rt_mean_ms'] = np.mean(rts)
        total = correct + wrong
        row['pr_accuracy'] = correct / total if total > 0 else 0
        row['pr_level_final'] = final_level
        
    return row

