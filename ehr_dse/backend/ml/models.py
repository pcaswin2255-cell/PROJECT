import os
import json
import random
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
from sklearn.preprocessing import StandardScaler
import joblib
from datetime import datetime, timedelta
import kagglehub
from kagglehub import KaggleDatasetAdapter

def load_mimic_data():
    """Load and process real patient data from MIMIC-III via KaggleHub."""
    print("Downloading/Loading MIMIC-III dataset from Kaggle (chanhainguyen/mimic-iii)...")
    
    # Try downloading or loading from cache
    try:
        base_path = kagglehub.dataset_download("chanhainguyen/mimic-iii")
    except Exception as e:
        print(f"Error downloading new dataset: {e}. Falling back to demo dataset.")
        base_path = kagglehub.dataset_download("asjad99/mimiciii")
        base_path = os.path.join(base_path, "mimic-iii-clinical-database-demo-1.4/")

    # Path helper to resolve nested vs flat structures
    def get_csv_path(filename):
        nested_path = os.path.join(base_path, filename, filename)
        if os.path.exists(nested_path):
            return nested_path
        flat_path = os.path.join(base_path, filename)
        return flat_path

    # Read with nrows to prevent memory errors with the large dataset
    patients_df = pd.read_csv(get_csv_path("PATIENTS.csv"), nrows=500).rename(columns=str.upper)
    diagnoses_df = pd.read_csv(get_csv_path("DIAGNOSES_ICD.csv"), nrows=5000).rename(columns=str.upper)
    d_icd_df = pd.read_csv(get_csv_path("D_ICD_DIAGNOSES.csv")).rename(columns=str.upper)
    prescriptions_df = pd.read_csv(get_csv_path("PRESCRIPTIONS.csv"), nrows=5000).rename(columns=str.upper)
    labevents_df = pd.read_csv(get_csv_path("LABEVENTS.csv"), nrows=20000).rename(columns=str.upper)
    d_labitems_df = pd.read_csv(get_csv_path("D_LABITEMS.csv")).rename(columns=str.upper)

    print("Processing MIMIC-III records...")
    
    # Join diagnoses with their readable names
    diagnoses_full = diagnoses_df.merge(d_icd_df, on='ICD9_CODE', how='left')
    
    # Identify some common lab item IDs for our risk classifier
    # e.g., Glucose, HbA1c, Creatinine, Hemoglobin
    # We will simulate the values if they are missing to ensure the ML model can train, 
    # but we'll try to extract them if possible. Since it's a demo dataset, 
    # some patients might lack specific labs. 
    # We'll use a mix of real and imputed data to keep the simulation robust.
    
    patients = []
    
    # Pre-filter labevents to speed up lookup
    # 50931: Glucose, 50852: HbA1c, 50912: Creatinine, 51222: Hemoglobin
    valid_itemids = {50931, 50852, 50912, 51222}
    labs_filtered = labevents_df[labevents_df['ITEMID'].isin(valid_itemids)]
    
    for _, row in patients_df.iterrows():
        subject_id = row['SUBJECT_ID']
        
        # Calculate a rough age (MIMIC shifts dates, so we assign a stable random age)
        age = random.randint(30, 85)
        
        # Get Diagnoses
        patient_diags = diagnoses_full[diagnoses_full['SUBJECT_ID'] == subject_id]['SHORT_TITLE'].dropna().unique().tolist()
        patient_diags = [str(d) for d in patient_diags[:5]] # Keep top 5
        
        # Get Medications
        patient_meds = prescriptions_df[prescriptions_df['SUBJECT_ID'] == subject_id]['DRUG'].dropna().unique().tolist()
        patient_meds = [str(m) for m in patient_meds[:5]] # Keep top 5
        
        # Check clinical conditions based on real diagnoses
        has_diabetes = any('diab' in d.lower() for d in patient_diags)
        has_cardio = any('heart' in d.lower() or 'hypert' in d.lower() for d in patient_diags)
        
        # Query real labs for this patient from MIMIC
        patient_labs = labs_filtered[labs_filtered['SUBJECT_ID'] == subject_id]
        
        def get_real_lab(item_id, fallback_val):
            matches = patient_labs[patient_labs['ITEMID'] == item_id]
            if not matches.empty:
                val = matches.iloc[0]['VALUENUM']
                if pd.notna(val) and val > 0:
                    return float(val)
            return float(fallback_val)
            
        # Extract or simulate parameters
        glucose_fallback = np.random.normal(150, 30) if has_diabetes else np.random.normal(90, 15)
        glucose = int(get_real_lab(50931, glucose_fallback))
        
        hba1c_fallback = np.random.normal(8.0, 1.0) if has_diabetes else np.random.normal(5.2, 0.4)
        hba1c = round(get_real_lab(50852, hba1c_fallback), 1)
        
        creatinine_fallback = np.random.normal(1.2, 0.3)
        creatinine = round(get_real_lab(50912, creatinine_fallback), 1)
        
        hemoglobin_fallback = np.random.normal(13, 2)
        hemoglobin = round(get_real_lab(51222, hemoglobin_fallback), 1)
        
        # Simulate vitals not available in LABEVENTS
        systolic_bp = int(np.random.normal(150, 20)) if has_cardio else int(np.random.normal(115, 10))
        diastolic_bp = int(np.random.normal(90, 15)) if has_cardio else int(np.random.normal(75, 10))
        
        # Determine Risk Label based on clinical thresholds
        risk = "Low"
        if glucose > 200 or hba1c > 8.0 or systolic_bp > 160 or creatinine > 2.0:
            risk = "High"
        elif glucose > 140 or hba1c > 6.5 or systolic_bp > 140 or creatinine > 1.2:
            risk = "Medium"
            
        # Seed the random picker with subject_id to keep names stable and deterministic
        male_names = ["James", "John", "Robert", "Michael", "William", "David", "Richard", "Joseph", "Thomas", "Charles", "Christopher", "Daniel", "Matthew", "Anthony", "Mark", "Donald", "Steven", "Paul", "Andrew", "Joshua"]
        female_names = ["Mary", "Patricia", "Jennifer", "Linda", "Elizabeth", "Barbara", "Susan", "Jessica", "Sarah", "Karen", "Lisa", "Nancy", "Betty", "Sandra", "Margaret", "Ashley", "Kimberly", "Emily", "Donna", "Michelle"]
        last_names = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson", "White", "Harris"]
        
        rng = random.Random(subject_id)
        last_name = rng.choice(last_names)
        if row['GENDER'] == 'M':
            first_name = rng.choice(male_names)
        else:
            first_name = rng.choice(female_names)
        full_name = f"{first_name} {last_name}"
            
        patient = {
            "id": f"MIMIC-{subject_id}",
            "name": full_name,
            "age": age,
            "glucose": glucose,
            "hba1c": hba1c,
            "systolic_bp": systolic_bp,
            "diastolic_bp": diastolic_bp,
            "creatinine": creatinine,
            "hemoglobin": hemoglobin,
            "diagnoses": patient_diags,
            "medications": patient_meds,
            "risk_label": risk
        }
        patients.append(patient)
        
    return patients

def generate_access_logs(patients, num_logs=600, anomaly_ratio=0.15):
    """Generate access logs correlated with real patients."""
    np.random.seed(42)
    random.seed(42)
    
    logs = []
    num_anomalies = int(num_logs * anomaly_ratio)
    
    patient_ids = [p['id'] for p in patients] if patients else ["P001"]
    
    for i in range(num_logs):
        is_anomaly = i < num_anomalies
        
        if is_anomaly:
            hour_of_day = random.choice([0, 1, 2, 3, 22, 23])
            day_of_week = random.choice([5, 6]) # Weekend
            access_count = random.randint(50, 200) # Mass record access
            session_duration = random.randint(120, 600) 
            actor_type = random.choice([2, 3]) 
        else:
            hour_of_day = random.randint(8, 18)
            day_of_week = random.randint(0, 4) 
            access_count = random.randint(1, 10)
            session_duration = random.randint(5, 45)
            actor_type = random.choice([0, 1])
            
        log = {
            "log_id": f"L{i:04d}",
            "target_patient": random.choice(patient_ids),
            "hour_of_day": hour_of_day,
            "day_of_week": day_of_week,
            "access_count": access_count,
            "session_duration": session_duration,
            "actor_type": actor_type,
            "is_anomaly": 1 if is_anomaly else 0 
        }
        logs.append(log)
        
    random.shuffle(logs)
    return logs


class RiskClassifier:
    """Random Forest for Risk Classification."""
    def __init__(self):
        self.model = RandomForestClassifier(n_estimators=200, class_weight='balanced', random_state=42)
        self.scaler = StandardScaler()
        
    def prepare_data(self, patients):
        df = pd.DataFrame(patients)
        features = ['age', 'glucose', 'hba1c', 'systolic_bp', 'diastolic_bp', 'creatinine', 'hemoglobin']
        X = df[features]
        y = df['risk_label']
        return X, y

    def train(self, patients):
        X, y = self.prepare_data(patients)
        X_scaled = self.scaler.fit_transform(X)
        self.model.fit(X_scaled, y)
        
        y_pred = self.model.predict(X_scaled)
        acc = accuracy_score(y, y_pred)
        print(f"Risk Classifier Training Accuracy: {acc:.2f}")

    def predict(self, features_dict):
        df = pd.DataFrame([features_dict])
        features = ['age', 'glucose', 'hba1c', 'systolic_bp', 'diastolic_bp', 'creatinine', 'hemoglobin']
        X = df[features]
        X_scaled = self.scaler.transform(X)
        pred = self.model.predict(X_scaled)[0]
        probs = self.model.predict_proba(X_scaled)[0]
        return pred, dict(zip(self.model.classes_, probs))


class AnomalyDetector:
    """Isolation Forest for Access Anomaly Detection."""
    def __init__(self):
        self.model = IsolationForest(n_estimators=200, contamination=0.15, random_state=42)
        
    def prepare_data(self, logs):
        df = pd.DataFrame(logs)
        features = ['hour_of_day', 'day_of_week', 'access_count', 'session_duration', 'actor_type']
        X = df[features]
        y = df['is_anomaly'] 
        return X, y

    def train(self, logs):
        X, y = self.prepare_data(logs)
        self.model.fit(X)
        
        y_pred_if = self.model.predict(X)
        y_pred = (y_pred_if == -1).astype(int) 
        
        acc = accuracy_score(y, y_pred)
        prec = precision_score(y, y_pred, zero_division=0)
        rec = recall_score(y, y_pred, zero_division=0)
        f1 = f1_score(y, y_pred, zero_division=0)
        print(f"Anomaly Detector metrics - Acc: {acc:.2f}, Prec: {prec:.2f}, Rec: {rec:.2f}, F1: {f1:.2f}")

    def predict(self, log_dict):
        df = pd.DataFrame([log_dict])
        features = ['hour_of_day', 'day_of_week', 'access_count', 'session_duration', 'actor_type']
        X = df[features]
        pred = self.model.predict(X)[0]
        is_anomaly = bool(pred == -1)
        score = float(self.model.decision_function(X)[0])
        return is_anomaly, score


class ModelManager:
    def __init__(self, models_dir="models"):
        self.models_dir = models_dir
        os.makedirs(models_dir, exist_ok=True)
        
        self.risk_classifier = RiskClassifier()
        self.anomaly_detector = AnomalyDetector()
        
    def generate_and_train_all(self):
        print("Fetching and processing data...")
        patients = load_mimic_data()
        logs = generate_access_logs(patients, 600)
        
        with open(os.path.join(self.models_dir, 'patients.json'), 'w') as f:
            json.dump(patients, f, indent=2)
        with open(os.path.join(self.models_dir, 'access_logs.json'), 'w') as f:
            json.dump(logs, f, indent=2)
            
        print("Training Risk Classifier...")
        self.risk_classifier.train(patients)
        joblib.dump(self.risk_classifier, os.path.join(self.models_dir, 'risk_classifier.pkl'))
        
        print("Training Anomaly Detector...")
        self.anomaly_detector.train(logs)
        joblib.dump(self.anomaly_detector, os.path.join(self.models_dir, 'anomaly_detector.pkl'))
        
        print("Models and data saved successfully.")
        return patients

    def load_models(self):
        try:
            self.risk_classifier = joblib.load(os.path.join(self.models_dir, 'risk_classifier.pkl'))
            self.anomaly_detector = joblib.load(os.path.join(self.models_dir, 'anomaly_detector.pkl'))
            return True
        except Exception as e:
            print(f"Error loading models: {e}")
            return False

if __name__ == "__main__":
    manager = ModelManager(models_dir="../../models")
    manager.generate_and_train_all()
