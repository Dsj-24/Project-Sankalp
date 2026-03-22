import pandas as pd
import numpy as np
import json
from sankalp.core.database import SessionLocal
from sankalp.core.models import DBSession, DBEvent
import os

def extract_features(output_path: str = "features_per_session.xlsx"):
    """
    Extracts raw game events from sankalp.db SQLite database
    and computes aggregated session-level statistical features.
    """
    db = SessionLocal()
    
    sessions = db.query(DBSession).all()
    
    if not sessions:
        print("No sessions found in database.")
        db.close()
        return
        
    features = []
    
    for sess in sessions:
        row = {
            "session_id": sess.id,
            "player_id": sess.player_id,
            "age": sess.age,
            "gender": sess.gender,
            "handedness": sess.handedness,
            "difficulty": sess.difficulty,
            "diagnosis_label": sess.diagnosis_label,
            "medication": sess.medication,
            "created_at": sess.created_at
        }
        
        # Get all events for session
        events = db.query(DBEvent).filter(DBEvent.session_id == sess.id).all()
        
        # Separate events by game
        sr_events = [e for e in events if e.game_type == "space_ranger"]
        war_events = [e for e in events if e.game_type == "whack_a_rat"]
        bw_events = [e for e in events if e.game_type == "buzz_wire"]
        pr_events = [e for e in events if e.game_type == "pattern_recall"]
        
        # 1. Space Ranger
        if sr_events:
            scores = []
            for e in sr_events:
                val = json.loads(e.event_value)
                if 'score_total' in val:
                    scores.append(val['score_total'])
            if scores:
                row['attention_final_score'] = scores[-1]
                
        # 2. Whack a Rat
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
            
        # 3. Buzz Wire
        if bw_events:
            for e in bw_events:
                val = json.loads(e.event_value)
                if e.event_type == 'game_over':
                    row['bw_time_ms'] = val.get('total_time_ms', 0)
                    row['bw_hits_final'] = val.get('mistakes', 0)
                    
        # 4. Pattern Recall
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
            
        features.append(row)
        
    db.close()
    
    if features:
        df = pd.DataFrame(features)
        df.to_excel(output_path, index=False)
        print(f"Extracted features from {len(features)} sessions to {output_path}")

if __name__ == "__main__":
    extract_features()
