"""Generate synthetic game data for the Sankalp ADHD screening framework.

Creates realistic-looking game event logs for all cognitive games with
statistically differentiated ADHD vs Non-ADHD profiles. Outputs Excel
files to data/seed/ and aggregates features.
"""

import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd


SEED = 42
random.seed(SEED)
np.random.seed(SEED)

BASE = Path(__file__).parent.parent.resolve()
SEED_DIR = BASE / "data" / "seed"


def generate_session_metadata(
    n_sessions: int = 50,
) -> pd.DataFrame:
    """Generate session metadata with balanced ADHD / Non-ADHD labels."""
    rows = []
    for i in range(n_sessions):
        label = "ADHD" if i < n_sessions // 2 else "Non-ADHD"
        pid = f"player_{i:03d}"
        sid = str(uuid.uuid4())
        age = random.randint(5, 14)
        gender = random.choice(["Male", "Female"])
        handedness = random.choice(["Right", "Left", "Ambidextrous"])
        medication = random.choice(["Yes", "No", "Unknown"])
        dt = (datetime.now() - timedelta(days=random.randint(0, 90))).isoformat(
            timespec="seconds"
        )

        for game in ["Space Ranger", "Whack-a-Rat", "Treasure Trail"]:
            rows.append(
                {
                    "session_id": sid,
                    "player_id": pid,
                    "age": age,
                    "gender": gender,
                    "handedness": handedness,
                    "diagnosis_label": label,
                    "medication": medication,
                    "date_time": dt,
                    "game_name": game,
                }
            )
    return pd.DataFrame(rows)


def generate_attention_data(
    metadata: pd.DataFrame,
) -> pd.DataFrame:
    """Generate Space Ranger (attention) event logs."""
    rows = []
    sessions = metadata[metadata["game_name"] == "Space Ranger"]

    for _, sess in sessions.iterrows():
        sid = sess["session_id"]
        pid = sess["player_id"]
        is_adhd = sess["diagnosis_label"] == "ADHD"
        difficulty = random.choice(["Easy", "Medium", "Hard"])

        n_events = random.randint(15, 40)
        score = 0
        rockets_hit = 0
        base_ts = int(datetime.now().timestamp() * 1000)

        for j in range(n_events):
            ts = base_ts + j * random.randint(800, 3000)

            if is_adhd:
                event_type = random.choices(
                    ["hit_alien", "hit_rocket", "alien_passed", "fire", "move"],
                    weights=[25, 15, 25, 20, 15],
                )[0]
            else:
                event_type = random.choices(
                    ["hit_alien", "hit_rocket", "alien_passed", "fire", "move"],
                    weights=[40, 5, 10, 30, 15],
                )[0]

            if event_type == "hit_alien":
                score += 2
            elif event_type == "hit_rocket":
                score -= 1
                rockets_hit += 1

            rows.append(
                {
                    "session_id": sid,
                    "player_id": pid,
                    "timestamp_ms": ts,
                    "gaze_x": round(random.uniform(0, 100), 1),
                    "gaze_y": round(random.uniform(0, 100), 1),
                    "confidence": round(random.uniform(0.5, 1.0), 2),
                    "difficulty": difficulty,
                    "event_type": event_type,
                    "event_value": f'{{"x": {random.randint(5, 95)}}}',
                    "score_total": max(0, score),
                    "rockets_hit_total": rockets_hit,
                }
            )

    return pd.DataFrame(rows)


def generate_reaction_time_data(
    metadata: pd.DataFrame,
) -> pd.DataFrame:
    """Generate Whack-a-Rat (reaction time) event logs."""
    rows = []
    sessions = metadata[metadata["game_name"] == "Whack-a-Rat"]

    for _, sess in sessions.iterrows():
        sid = sess["session_id"]
        pid = sess["player_id"]
        is_adhd = sess["diagnosis_label"] == "ADHD"
        difficulty = random.choice(["Easy", "Medium", "Hard"])

        n_spawns = random.randint(12, 25)
        score = 0
        missed = 0
        base_ts = int(datetime.now().timestamp() * 1000)

        for j in range(n_spawns):
            ts = base_ts + j * random.randint(1000, 2500)
            spawn_ts = ts - random.randint(200, 800)

            if is_adhd:
                whacked = random.random() < 0.55
                rt_ms = max(100, int(np.random.normal(650, 200)))
            else:
                whacked = random.random() < 0.80
                rt_ms = max(100, int(np.random.normal(400, 100)))

            if whacked:
                score += 1
            else:
                missed += 1
                rt_ms = None  # type: ignore[assignment]

            rows.append(
                {
                    "session_id": sid,
                    "player_id": pid,
                    "timestamp_ms": ts,
                    "difficulty": difficulty,
                    "rat_spawn_time": spawn_ts,
                    "reaction_time_ms": rt_ms,
                    "whacked": whacked,
                    "score_total": score,
                    "rats_missed_total": missed,
                }
            )

    return pd.DataFrame(rows)


def generate_memory_data(
    metadata: pd.DataFrame,
) -> pd.DataFrame:
    """Generate Treasure Trail (N-back memory) event logs."""
    rows = []
    sessions = metadata[metadata["game_name"] == "Treasure Trail"]

    for _, sess in sessions.iterrows():
        sid = sess["session_id"]
        pid = sess["player_id"]
        is_adhd = sess["diagnosis_label"] == "ADHD"
        difficulty = random.choice(["Easy", "Medium", "Hard"])

        n_back = {"Easy": 1, "Medium": 2, "Hard": 3}[difficulty]
        n_trials = random.randint(12, 25)
        score = 0

        for trial in range(n_trials):
            match_expected = random.random() < 0.4
            pos = random.randint(0, 8)

            if is_adhd:
                correct = random.random() < 0.55
                rt_ms = max(200, int(np.random.normal(1200, 400)))
            else:
                correct = random.random() < 0.82
                rt_ms = max(200, int(np.random.normal(800, 200)))

            if correct:
                score += 1

            player_response = match_expected if correct else (not match_expected)

            rows.append(
                {
                    "session_id": sid,
                    "player_id": pid,
                    "difficulty": difficulty,
                    "trial_number": trial + 1,
                    "n_back": n_back,
                    "treasure_position": pos,
                    "match_expected": match_expected,
                    "player_response": player_response,
                    "correct": correct,
                    "reaction_time_ms": rt_ms,
                    "score_total": score,
                }
            )

    return pd.DataFrame(rows)


def main() -> None:
    """Generate all synthetic data files."""
    SEED_DIR.mkdir(parents=True, exist_ok=True)

    print("Generating session metadata...")
    meta = generate_session_metadata(n_sessions=50)
    meta.to_excel(SEED_DIR / "session_metadata.xlsx", index=False)

    print("Generating Space Ranger (attention) data...")
    att = generate_attention_data(meta)
    att.to_excel(SEED_DIR / "attention_results.xlsx", index=False)

    print("Generating Whack-a-Rat (reaction time) data...")
    rt = generate_reaction_time_data(meta)
    rt.to_excel(SEED_DIR / "reaction_time_results.xlsx", index=False)

    print("Generating Treasure Trail (memory) data...")
    mem = generate_memory_data(meta)
    mem.to_excel(SEED_DIR / "short_term_memory_results.xlsx", index=False)

    # Aggregate features using the sankalp package
    from sankalp.core.features import aggregate_features

    print("Aggregating features...")
    aggregate_features(
        attention_path=str(SEED_DIR / "attention_results.xlsx"),
        reaction_path=str(SEED_DIR / "reaction_time_results.xlsx"),
        memory_path=str(SEED_DIR / "short_term_memory_results.xlsx"),
        session_metadata_path=str(SEED_DIR / "session_metadata.xlsx"),
        output_path=str(SEED_DIR / "features_per_session.xlsx"),
    )

    print(f"\n✅ All synthetic data written to {SEED_DIR}/")
    print(f"   - session_metadata.xlsx ({len(meta)} rows)")
    print(f"   - attention_results.xlsx ({len(att)} rows)")
    print(f"   - reaction_time_results.xlsx ({len(rt)} rows)")
    print(f"   - short_term_memory_results.xlsx ({len(mem)} rows)")
    print(f"   - features_per_session.xlsx (aggregated)")


if __name__ == "__main__":
    main()
