# 🎭 Sankalp Project: Review Panel Demonstration Guide

Here is the perfect sequence to demonstrate the full Artificial Intelligence pipeline—from gameplay measurements to database extraction, training, and live inference—to your academic/project review panel.

## Part 1: The Live User Demo (Data Collection & Inference)
**Speak to the panel:** *"First, we will demonstrate how the system collects real-time patient measurements and uses our trained transformer weights to instantly predict an ADHD risk score."*

1. **Start the App:** Ensure your backend is running (`uvicorn sankalp.api.main:app --reload --port 8000`).
2. **Play the Games:** Open `http://localhost:8000`. Fill out the intake form and play through a full round of all 4 games. 
3. **Trigger the Inference:** After the final game (Pattern Recall), the system will enter the 30-second "Loading Data" screen. 
4. **Explain the Backend:** While the screen spins, tell the panel:
   > *"Behind the scenes, the browser just sent thousands of JSON log events (coordinates, timestamps, hits, misses) securely to our SQLite database. FastAPI is currently extracting those granular rows and mathematically aggregating them into a feature vector (e.g. reaction time variance, memory accuracy). It is feeding those vector metrics directly into our PyTorch Neural Network."*
5. **Show the Result:** The screen will load the **Real AI Prediction**. Thanks to the update we just made, the percentage (e.g., 85%) and the color-coded feedback (High/Medium/Low risk) is an actual live inference calculation from the `.pth` model in your artifacts folder!

## Part 2: The Machine Learning Pipeline (Under the Hood)
**Speak to the panel:** *"Now that you've seen the live clinical tool, we will show you our MLOps pipeline and how we mathematically trained this neural network using historical baseline data."*

1. **Extract the Features**
   - Open a fresh terminal and run: `python scripts/extract_features.py`
   - **Explain:** *"This script queries the entire database of past sessions. It parses the raw chronological clicks and calculates the session-level metrics, exporting them to a clean `features_per_session.xlsx` dataset."*
   
2. **Train the Model**
   - Run: `python scripts/train_neuroformer_v2.py`
   - **Explain:** *"This script loads the extracted features and standardizes them using a StandardScaler to prevent vanishing gradients. It then trains the Neuroformer architecture—using an AdamW optimizer—against our ADHD labels. The resulting model weights (`neuroformer_model.pth`) are saved gracefully to the artifacts folder, where the live web server automatically loads them into RAM."*

3. **Show the MLflow Dashboard (The "Wow" Factor ✨)**
   - Run: `mlflow ui --backend-store-uri sqlite:///mlruns.db`
   - Open `http://127.0.0.1:5000` in your browser and click on your "Sankalp_ADHD_Screening" experiments.
   - **Explain:** *"To ensure clinical validity, we use MLflow, an industry-standard Machine Learning Operations dashboard. Here, you can see the tracked history of all our training runs, complete with visualized graphs of our Cross-Entropy Loss dropping, and our F1-Scores and Accuracy metrics scaling over time."*

---
### 💡 Pro-Tips for the Presentation
* **Leave the MLflow Server Running:** Start the `mlflow ui` command *before* your presentation starts and leave the tab open in your browser, so you can just click over to it instantly for the wow-factor.
* **Play Poorly on Purpose:** If you want to demonstrate the "High Risk" red screen, deliberately miss a lot of rats, bump the walls intentionally in Buzz Wire, and fail Pattern Recall early. The Neural Network will accurately grade your erratic features and output a high ADHD pattern score!
