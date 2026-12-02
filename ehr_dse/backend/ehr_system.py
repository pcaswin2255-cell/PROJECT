import os
import json
import base64
import time
from .crypto.dse import DSEScheme
from .blockchain.redactable_chain import RedactableBlockchain, Transaction
from .ml.models import ModelManager

class EHRSystem:
    """Integration layer connecting DSE, Blockchain, and ML models."""
    def __init__(self, models_dir="models"):
        self.dse = DSEScheme()
        self.blockchain = RedactableBlockchain(difficulty=2)
        self.model_manager = ModelManager(models_dir=models_dir)
        
        self.patient_store = {}
        
        # Paths for persistence
        self.dse_path = os.path.join(models_dir, 'dse_state.json')
        self.chain_path = os.path.join(models_dir, 'blockchain.json')
        self.store_path = os.path.join(models_dir, 'patient_store.json')
        
        # Load state if it exists
        models_loaded = self.model_manager.load_models()
        dse_loaded = self.dse.load(self.dse_path)
        chain_loaded = self.blockchain.load(self.chain_path)
        store_loaded = False
        
        if os.path.exists(self.store_path):
            try:
                with open(self.store_path, 'r') as f:
                    self.patient_store = json.load(f)
                store_loaded = True
            except:
                pass
                
        if not (models_loaded and dse_loaded and chain_loaded and store_loaded):
            print("Incomplete state found. Generating fresh data from MIMIC-III...")
            # Reset
            self.dse = DSEScheme()
            self.blockchain = RedactableBlockchain(difficulty=2)
            self.patient_store = {}
            
            patients = self.model_manager.generate_and_train_all()
            for p in patients:
                self.add_patient(p)
                
    def _save_state(self):
        """Save the current state to disk."""
        self.dse.save(self.dse_path)
        self.blockchain.save(self.chain_path)
        with open(self.store_path, 'w') as f:
            json.dump(self.patient_store, f, indent=2)

    def add_patient(self, patient_data: dict) -> bool:
        doc_id = patient_data['id']
        self.patient_store[doc_id] = patient_data
        
        # 1. Update DSE Index for keywords (diagnoses, medications)
        keywords = patient_data.get('diagnoses', []) + patient_data.get('medications', [])
        for kw in keywords:
            self.dse.add(kw.lower(), doc_id)
            
        # 2. Add to Blockchain
        # Encrypt the full record for blockchain using DSE's general AES key
        record_bytes = json.dumps(patient_data).encode('utf-8')
        enc_record = self.dse.encryptor.encrypt(record_bytes)
        enc_record_b64 = base64.b64encode(enc_record).decode('utf-8')
        
        tx = Transaction(patient_id=doc_id, action="ADD", data=enc_record_b64)
        self.blockchain.add_transaction(tx)
        self.blockchain.mine_pending_transactions()
        self._save_state()
        
        return True

    def delete_patient(self, doc_id: str) -> bool:
        if doc_id not in self.patient_store:
            return False
            
        patient_data = self.patient_store[doc_id]
        
        # 1. Update DSE Index (Backward Privacy)
        keywords = patient_data.get('diagnoses', []) + patient_data.get('medications', [])
        for kw in keywords:
            self.dse.delete(kw.lower(), doc_id)
            
        # 2. Add deletion transaction to Blockchain
        tx = Transaction(patient_id=doc_id, action="DELETE", data="{}")
        self.blockchain.add_transaction(tx)
        self.blockchain.mine_pending_transactions()
        
        # Remove from local store
        del self.patient_store[doc_id]
        self._save_state()
        return True

    def search_keyword(self, keyword: str, role: str = "Doctor") -> dict:
        start_time = time.perf_counter()
        kw_clean = keyword.lower().strip()
        
        # 1. Enforce Smart Contract Access Policy Checks (ABAC)
        allowed_kws = self.blockchain.access_policies.get(role, [])
        if "*" not in allowed_kws and kw_clean not in allowed_kws:
            raise PermissionError(f"Smart Contract Policy Violation: Role '{role}' does not possess query permission for keyword '{keyword}'.")
            
        # 2. DSE Search (returns detailed dict)
        search_res = self.dse.search(kw_clean)
        doc_ids = search_res["live_docs"]
        
        # 3. Fetch and decrypt records
        results = []
        for did in doc_ids:
            if did in self.patient_store:
                results.append(self.patient_store[did])
                
        latency_ms = (time.perf_counter() - start_time) * 1000
        
        return {
            "results": results,
            "verification_proof": search_res["verification_proof"],
            "counter": search_res["counter"],
            "added_docs": search_res["added_docs"],
            "deleted_docs": search_res["deleted_docs"],
            "addresses": search_res["addresses"],
            "latency_ms": round(latency_ms, 3),
            "policy_verified": True
        }

    def get_patient(self, doc_id: str) -> dict:
        if doc_id in self.patient_store:
            p = self.patient_store[doc_id].copy()
            # Predict risk on the fly
            try:
                pred, probs = self.model_manager.risk_classifier.predict(p)
                p['ml_risk'] = pred
                p['ml_risk_probs'] = probs
            except Exception as e:
                print(f"ML Risk error: {e}")
            return p
        return None

    def redact_patient_record(self, block_index: int, tx_index: int, trapdoor: str) -> bool:
        new_data = base64.b64encode(b"REDACTED_BY_GDPR_ARTICLE_17").decode('utf-8')
        success = self.blockchain.redact_block(block_index, tx_index, new_data, trapdoor)
        if success:
            self._save_state()
        return success

    def check_access_anomaly(self, log_dict: dict) -> dict:
        is_anomaly, score = self.model_manager.anomaly_detector.predict(log_dict)
        return {
            "is_anomaly": is_anomaly,
            "anomaly_score": score
        }
