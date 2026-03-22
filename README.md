# Project Sankalp 🧠

A product-grade, High-Performance ADHD Screening application using sequence-based event interactions and a Transformer-backed Neural Network (Neuroformer).

This repository represents the full transformation of the original *Sankalp* capstone project into a modern, scalable AI/Engineering product.

## 🚀 Setup & Installation

### 1. Prerequisites
- Python 3.10+
- Node/NPM (Optional if you want to bundle JS, but we use native HTML5/JS for zero-build frontend)
- A modern browser with Webcam access

### 2. Installation
```bash
# 1. Clone the repository
git clone <your-repo-url>
cd my-streamlit-app

# 2. Create and activate a Virtual Environment
python -m venv .venv

# Windows:
.venv\Scripts\activate
# Mac/Linux:
source .venv/bin/activate

# 3. Install backend dependencies
pip install fastapi uvicorn pydantic pydantic-settings sqlalchemy mlflow scikit-learn imbalanced-learn torch pandas numpy
```

### 3. Running the Application
```bash
# Start the FastAPI backend and HTML frontend server
uvicorn sankalp.api.main:app --reload --port 8000
```
Open your browser and navigate to **[http://localhost:8000](http://localhost:8000)**.

---

## 🏗️ The Application Flow & Architecture

How does a child's game session turn into an ADHD risk prediction? Here is the complete end-to-end flow:

### 1. The Intake (User Input)
When the user visits `http://localhost:8000`, they are greeted by the `app.js` intake form. The parent/clinician enters demographic details (Age, Gender, Handedness) and optionally medical history (Diagnosis, Medication).
* **Backend Action**: When submitted, the JS makes a `POST /api/v1/sessions` request to FastAPI.
* **Storage**: FastAPI uses SQLAlchemy (`sankalp/core/models.py`) to instantly create a new `Session` row in the SQLite/PostgreSQL database and returns a unique `session_id`.

### 2. High-Performance Gameplay & Gaze Tracking
The child plays three HTML5 Canvas / Javascript games (Space Ranger, Whack-a-Rat, Treasure Trail).
* **Webcam Integration**: During gameplay, the browser requests camera permission. `WebGazer.js` runs entirely on the client-side, finding the child's pupils and mapping their gaze to X/Y coordinates on the screen at 60fps.
* **Event Logging**: Every movement, click, hit, and miss is logged into an array by the game engines (`space_ranger.js`, etc.) alongside the current Gaze X/Y coordinates.

### 3. Data Synchronization
When a 30-second game ends, the JS collects the batched event array.
* **Backend Action**: It sends a `POST /api/v1/sessions/{session_id}/events` request.
* **Storage**: FastAPI writes these thousands of granular events into the `Events` database table, strongly linked to the initial Session.

### 4. Feature Extraction & Machine Learning Pipeline
*This maps directly to the flow described in the `Journal_final.pdf`.*
* **Aggregation**: The raw chronological events (clicks, gaze, misses) are too noisy for a neural network. A background script (`sankalp/core/features.py` - *upcoming in Phase 4*) aggregates the events into a single "Feature Vector" per session. For example: `rt_mean` (average reaction time), `rt_std` (reaction time variance), and `attention_score`.
* **StandardScaler**: Because reaction times are in milliseconds (e.g., 340) and accuracy ranges from 0-1 (e.g., 0.85), Neural Networks struggle to learn. We apply a `StandardScaler` (learned ONLY from the training dataset to prevent data leakage) to normalize all features to a mean of 0 and std of 1.

### 5. The Neuroformer Prediction
* **The Architecture**: The "Neuroformer" processes these scaled features. *Note: As stated in the journal limitation, the current baseline uses a sequence length of T=1, meaning self-attention degenerates into a residual MLP.* 
* **The Output**: The network multiplies these features across its hidden layers (128 dimensions) and outputs a final Softmax probability constraint: e.g., `P(ADHD) = 87%`.
* **Risk Tiers**: The system classifies the final score π(s) into Low (0-0.33), Medium (0.33-0.66), or High (0.66-1.0) risk tiers.

---

## 🧠 Frequent Questions & Architecture Deep Dive

### Q: Where is the training data actually stored?
There are two layers of data storage in this system:
1. **Raw Gameplay Database**: Every time a child plays, their raw 60fps clicks, misses, and gaze traces are written immediately to `sankalp.db` (a local SQLite database that acts like PostgreSQL) via FastAPI endpoints.
2. **Aggregated Features (`features_per_session.xlsx`)**: Neural Networks cannot learn from 10,000 raw clicks. You must extract "session features" (e.g., `rt_mean_ms`, `accuracy`, `attention_score`) from the database. The `scripts/train_neuroformer_v2.py` script reads from these aggregated features to train the model.

### Q: How does the app determine the detection of ADHD? (Classification Logic)
The app uses supervised machine learning to classify normal vs. ADHD patterns:
1. **Data Collection (Labeling)**: When recording data from known patients, you select "ADHD" or "Unknown/Non-ADHD" in the Intake form.
2. **Training**: The Neuroformer model looks at differences in the game metrics between the two groups. It learns that, for instance, high Reaction Time Variance + Low Gaze Attention strongly correlates with the ADHD label.
3. **Inference (Prediction)**: When a *new*, unknown patient plays the games, the `app.js` sends their game metrics to the FastAPI server. The server loads the trained `artifacts/neuroformer_model.pth` and runs their metrics through the neural network. The network outputs a mathematical percentage (e.g. 87% ADHD Risk) based on how closely their gameplay matches the historical ADHD patterns it learned.

### Q: Does the app train by itself while it runs?
**No.** *Training* and *Running the App* are two completely separated processes (this is standard MLOps practice):
*   **The App (`uvicorn sankalp.api.main:app`)**: This only *collects* raw data and *uses* the already-trained model (from the `artifacts/` folder) to make predictions. It does not train live.
*   **The Trainer (`python scripts/train_neuroformer_v2.py`)**: This is an offline script. You run this manually (e.g., once a week) after collecting enough new patient data to generate an updated `artifacts/neuroformer_model.pth`.

### Q: What is MLflow and how do I use it?
MLflow is a professional dashboard for tracking your Machine Learning experiments.
Whenever you run `python scripts/train_neuroformer_v2.py`, you might tweak the learning rate or add a new feature. MLflow logs the Accuracy, F1 Score, and Loss for *every single run* into `mlruns.db`.
*   **How to use it**: Open a second terminal and run `mlflow ui --backend-store-uri sqlite:///mlruns.db`. Open `http://127.0.0.1:5000` in your browser. You get a beautiful dashboard comparing all your previous model training runs so you can mathematically prove your AI is improving over time!

---

## ⚠️ Disclaimers
This software implements the architecture described in the *Sankalp* research paper. It is an experimental screening tool and does **not** constitute a clinical diagnosis of Attention-Deficit/Hyperactivity Disorder. Please consult a qualified pediatric psychiatrist or healthcare professional for clinical advice.
