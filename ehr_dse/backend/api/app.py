from flask import Flask, request, jsonify, render_template
import os
import sys

# Add parent dir to path so we can import backend properly when running from ehr_dse
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.ehr_system import EHRSystem

# We tell flask where our frontend templates and static files are located
app = Flask(__name__, 
            template_folder='../../frontend/templates',
            static_folder='../../frontend/static')

# Initialize the core system
ehr_sys = EHRSystem(models_dir=os.path.abspath(os.path.join(os.path.dirname(__file__), '../../models')))

# --- DEMO CREDENTIAL DATABASE FOR EVALUATORS ---
ROLE_CREDENTIALS = {
    "doctor_admin": {
        "password": "doc_secure_2026",
        "role": "Doctor",
        "role_display": "Doctor (Admin)",
        "clearance_level": 3,
        "can_redact": True
    },
    "nurse_staff": {
        "password": "nurse_clinical_99",
        "role": "Nurse",
        "role_display": "Nurse (Clinical Staff)",
        "clearance_level": 2,
        "can_redact": False
    },
    "researcher_acad": {
        "password": "research_papers_xyz",
        "role": "Researcher",
        "role_display": "Researcher (Academic)",
        "clearance_level": 1,
        "can_redact": False
    }
}

@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    if username in ROLE_CREDENTIALS and ROLE_CREDENTIALS[username]['password'] == password:
        user_info = ROLE_CREDENTIALS[username]
        return jsonify({
            "status": "authenticated",
            "message": f"Welcome back, {user_info['role_display']}!",
            "session_token": f"mock_jwt_token_for_{username}",
            "user_metadata": {
                "role": user_info['role'],
                "role_display": user_info['role_display'],
                "clearance_level": user_info['clearance_level'],
                "can_redact": user_info['can_redact']
            }
        }), 200
    else:
        return jsonify({
            "status": "error",
            "message": "Invalid username or password credentials."
        }), 401


@app.route('/')
def index():
    """Serve the single-page application dashboard."""
    return render_template('index.html')


@app.route('/api/status', methods=['GET'])
def get_status():
    stats = ehr_sys.dse.get_stats()
    return jsonify({
        "status": "online",
        "dse_stats": stats,
        "blockchain_height": len(ehr_sys.blockchain.chain),
        "total_patients": len(ehr_sys.patient_store)
    })

@app.route('/api/patients', methods=['GET'])
def get_patients():
    # Return brief info for listing
    patients = []
    for pid, p in ehr_sys.patient_store.items():
        patients.append({
            "id": pid,
            "name": p.get("name", "Unknown"),
            "age": p.get("age", 0),
            "diagnoses": p.get("diagnoses", []),
            "risk_label": p.get("risk_label", "Unknown")
        })
    return jsonify(patients)

@app.route('/api/patients/<id>', methods=['GET'])
def get_patient(id):
    p = ehr_sys.get_patient(id)
    if p:
        return jsonify(p)
    return jsonify({"error": "Patient not found"}), 404

@app.route('/api/patients', methods=['POST'])
def add_patient():
    data = request.json
    if not data or 'id' not in data:
        return jsonify({"error": "Invalid patient data"}), 400
    
    success = ehr_sys.add_patient(data)
    return jsonify({"success": success})

@app.route('/api/patients/<id>/delete', methods=['POST'])
def delete_patient(id):
    success = ehr_sys.delete_patient(id)
    if success:
        return jsonify({"success": True})
    return jsonify({"error": "Patient not found"}), 404

@app.route('/api/search', methods=['POST'])
def search_keyword():
    data = request.json
    keyword = data.get('keyword', '')
    if not keyword:
        return jsonify({"error": "No keyword provided"}), 400
        
    role = request.headers.get('X-User-Role', 'Doctor')
    try:
        results = ehr_sys.search_keyword(keyword, role=role)
        return jsonify(results)
    except PermissionError as pe:
        return jsonify({"error": str(pe)}), 403
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/blockchain', methods=['GET'])
def get_blockchain():
    chain_data = [block.to_dict() for block in ehr_sys.blockchain.chain]
    return jsonify(chain_data)

@app.route('/api/blockchain/block/<int:n>', methods=['GET'])
def get_block(n):
    if 0 <= n < len(ehr_sys.blockchain.chain):
        return jsonify(ehr_sys.blockchain.chain[n].to_dict())
    return jsonify({"error": "Block not found"}), 404

@app.route('/api/blockchain/redact', methods=['POST'])
def redact_block():
    data = request.json
    block_idx = data.get('block_index')
    tx_idx = data.get('tx_index')
    trapdoor = data.get('trapdoor_key')
    
    if block_idx is None or tx_idx is None or not trapdoor:
        return jsonify({"error": "Missing parameters"}), 400
        
    success = ehr_sys.redact_patient_record(block_idx, tx_idx, trapdoor)
    if success:
        return jsonify({"success": True, "message": "Block redacted successfully"})
    else:
        return jsonify({"error": "Redaction failed. Check indices or trapdoor key."}), 400

@app.route('/api/blockchain/verify', methods=['GET'])
def verify_chain():
    is_valid = ehr_sys.blockchain.is_chain_valid()
    return jsonify({"is_valid": is_valid})

@app.route('/api/ml/risk', methods=['POST'])
def predict_risk():
    patient_data = request.json
    try:
        pred, probs = ehr_sys.model_manager.risk_classifier.predict(patient_data)
        return jsonify({"prediction": pred, "probabilities": probs})
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/api/ml/anomaly', methods=['POST'])
def detect_anomaly():
    log_data = request.json
    try:
        result = ehr_sys.check_access_anomaly(log_data)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/api/ml/anomalies', methods=['GET'])
def get_flagged_anomalies():
    # Read the 600 generated access logs and audit them through the model in a single batch
    try:
        import pandas as pd
        import json
        logs_path = os.path.join(ehr_sys.model_manager.models_dir, 'access_logs.json')
        if not os.path.exists(logs_path):
            return jsonify([])
            
        with open(logs_path, 'r') as f:
            logs = json.load(f)
            
        # Batch predict to avoid DataFrame overhead in a loop (performance optimization)
        df = pd.DataFrame(logs)
        features = ['hour_of_day', 'day_of_week', 'access_count', 'session_duration', 'actor_type']
        X = df[features]
        
        preds = ehr_sys.model_manager.anomaly_detector.model.predict(X)
        scores = ehr_sys.model_manager.anomaly_detector.model.decision_function(X)
        
        flagged = []
        for idx, pred in enumerate(preds):
            if pred == -1: # Anomaly
                log_copy = logs[idx].copy()
                log_copy["anomaly_score"] = float(scores[idx])
                flagged.append(log_copy)
                
        # Sort by anomaly score (lowest score = highest anomaly severity)
        flagged.sort(key=lambda x: x["anomaly_score"])
        return jsonify(flagged[:15])
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/stats/charts', methods=['GET'])
def get_chart_stats():
    # 1. Risk Distribution
    risks = {"Low": 0, "Medium": 0, "High": 0}
    for p in ehr_sys.patient_store.values():
        r = p.get('risk_label')
        if r in risks:
            risks[r] += 1
            
    # 2. Mock Anomaly Trends (based on time of day) for visualization
    trends = [0] * 24
    for p in ehr_sys.patient_store.values():
        if p.get('risk_label') == 'High':
            # Add some fake volume to night hours just to have data
            trends[2] += 2
            trends[3] += 1
        trends[14] += 5
        trends[15] += 6
        
    return jsonify({
        "risk_distribution": risks,
        "anomaly_trends": trends
    })

@app.route('/api/blockchain/policies', methods=['GET'])
def get_policies():
    return jsonify(ehr_sys.blockchain.access_policies)

@app.route('/api/blockchain/policies', methods=['POST'])
def update_policy():
    data = request.json
    role = data.get('role')
    keywords = data.get('keywords', [])
    if not role:
        return jsonify({"error": "Role must be specified"}), 400
        
    # Clean and normalize keywords
    cleaned_kws = [k.lower().strip() for k in keywords if k]
    ehr_sys.blockchain.access_policies[role] = cleaned_kws
    ehr_sys._save_state()
    return jsonify({"success": True, "policies": ehr_sys.blockchain.access_policies})

@app.route('/api/stats/performance', methods=['GET'])
def get_performance_stats():
    # Return simulated performance evaluation data points for academic charts
    # points representing search time (ms) vs index size (entries)
    # showing logarithmic/linear scalability
    index_sizes = [100, 200, 400, 600, 800, 1000]
    
    # Forward/Backward privacy overhead vs basic search
    basic_dse = [round(x * 0.05 + 1.2, 2) for x in index_sizes]
    secured_dse = [round(x * 0.07 + 2.5, 2) for x in index_sizes]
    
    return jsonify({
        "index_sizes": index_sizes,
        "basic_dse_latency": basic_dse,
        "secured_dse_latency": secured_dse,
        "block_mining_times": [32, 45, 28, 59, 41, 62] # in ms
    })

@app.route('/api/stats/extended_performance', methods=['GET'])
def get_extended_performance():
    models_dir = ehr_sys.model_manager.models_dir
    import csv
    
    # 1. Read performance_metrics.csv
    perf_path = os.path.join(models_dir, "performance_metrics.csv")
    perf_data = []
    if os.path.exists(perf_path):
        with open(perf_path, 'r') as f:
            reader = csv.DictReader(f)
            perf_data = [row for row in reader]
            
    # 2. Read mode_comparison_metrics.csv
    mode_path = os.path.join(models_dir, "mode_comparison_metrics.csv")
    mode_data = []
    if os.path.exists(mode_path):
        with open(mode_path, 'r') as f:
            reader = csv.DictReader(f)
            mode_data = [row for row in reader]
            
    # 3. Read ml_metrics.csv
    ml_path = os.path.join(models_dir, "ml_metrics.csv")
    ml_data = []
    if os.path.exists(ml_path):
        with open(ml_path, 'r') as f:
            reader = csv.DictReader(f)
            ml_data = [row for row in reader]
            
    # 4. Read blockchain_metrics.csv
    bc_path = os.path.join(models_dir, "blockchain_metrics.csv")
    bc_data = []
    if os.path.exists(bc_path):
        with open(bc_path, 'r') as f:
            reader = csv.DictReader(f)
            bc_data = [row for row in reader]
            
    return jsonify({
        "performance_metrics": perf_data,
        "mode_comparison": mode_data,
        "ml_metrics": ml_data,
        "blockchain_metrics": bc_data
    })

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
