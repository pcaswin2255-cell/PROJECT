# A Dynamic Searchable Encryption Scheme with Forward and Backward Privacy over Redactable Blockchain for Electronic Health Records

A state-of-the-art secure Electronic Health Record (EHR) management system combining **Dynamic Searchable Encryption (DSE)**, a **Redactable Blockchain**, and **Machine Learning-driven Anomaly Detection**. This project provides secure, forward-and-backward private search over encrypted clinical data (using the MIMIC-III dataset) while maintaining an immutable yet redactable access log.

## ✨ Key Features & Enhancements

* **Dynamic Searchable Encryption (DSE):**
  * AES-256-GCM authenticated encryption for clinical records.
  * Search index mapping keywords to encrypted subkey addresses ($\text{addr} = \text{PRF}(K_{\text{addr}}, w \parallel c)$).
  * **Forward Privacy:** Counter-based address derivation prevents attackers from linking new insertions to previous search query tokens.
  * **Backward Privacy:** Tracks deleted records to ensure revoked documents are not returned in future searches.

* **Redactable Blockchain Ledger:**
  * Proof-of-Work (PoW) consensus for immutable logging of Add, Search, and Delete operations.
  * **Chameleon Hash Functions:** Allows authorized network administrators to redact/modify specific blocks without breaking the chain's cryptographic integrity (resolves "Right to be Forgotten" / GDPR compliance).

* **Machine Learning Security & Risk Auditing:**
  * **Random Forest Classifier (Clinical Risk):** Predicts patient clinical risk (Low, Medium, High) based on vital lab values (Accuracy: 1.00).
  * **Isolation Forest (Anomaly Detection):** Monitors system access patterns to flag anomalous behavior, acting as an Intrusion Detection System (F1-Score: ~0.99).

* **Advanced Dataset Integration (MIMIC-III):**
  * Automatically downloads and processes the real-world **MIMIC-III clinical database** (`chanhainguyen/mimic-iii`) via Kaggle.
  * Implements intelligent memory-safe row limitations (`nrows`) to efficiently handle the 6GB+ database without crashing standard CPU nodes.

* **Evaluation & Benchmark Suite (Modes 1 to 4):**
  A comprehensive benchmarking engine (`run_benchmarks.py`) compares execution latency across different architectural configurations:
  * **Mode 1:** Baseline SSE (Basic Searchable Encryption)
  * **Mode 2:** AES + DSE (Forward/Backward Private)
  * **Mode 3:** AES + DSE + Blockchain
  * **Mode 4:** AES + DSE + Blockchain + ABAC + ML (Full Proposed Architecture)

## 📊 Performance & System Metrics

The system dynamically measures and visualizes:
1. **Execution Latency:** Millisecond-precision tracking for Encryption, Search, Insert, Delete, and Blockchain Commits across varying dataset scales (100 to 1,000+ records).
2. **Resource Overhead:** Tracks active CPU load (%) and Memory consumption (RSS in MB) using `psutil`.
3. **Machine Learning Visualizations:**
   * **ROC / AUC Curves** ($AUC = 1.00$) for high-severity clinical risk classification.
   * **Multi-class Confusion Matrix** for clear evaluation of classification performance.
4. **Blockchain Core Metrics:** Block Mining (PoW) delays vs. Chameleon Hashing times.

## 🚀 Getting Started

### 1. Prerequisites
* Python 3.9+
* Required libraries (automatically installed if missing):
  ```bash
  pip install flask pycryptodome cryptography pandas scikit-learn matplotlib seaborn psutil kagglehub
  ```

### 2. Running the System
The system acts as a web dashboard and API server. To launch the platform:
```bash
python run.py
```
> **Note:** On first launch, the system will automatically download the MIMIC-III dataset from Kaggle, process the clinical records, train the machine learning models, build the encrypted DSE index, and mine the genesis blockchain blocks. This initialization takes roughly 15-30 seconds.

Navigate to **http://localhost:5000** in your browser to view the interactive dashboard.

### 3. Running the Benchmark Evaluation Suite
To execute the comparative evaluation script (essential for conference paper statistics):
```bash
python run_benchmarks.py
```
This script will:
* Evaluate Random Forest & Isolation Forest accuracy.
* Generate ROC and Confusion Matrix plots in `frontend/static/images/`.
* Benchmark Mode 1 through Mode 4 search latencies.
* Record latency, CPU, and memory metrics to CSV files in the `models/` directory.

## 📁 Repository Structure

* `backend/`
  * `crypto/`: AES encryption, DSE counter state logic, and PRF key derivation.
  * `blockchain/`: Proof-of-Work, Redactable nodes, and Chameleon hashing.
  * `ml/`: Patient data loader (MIMIC-III Kaggle integration), Random Forest, and Isolation Forest models.
  * `api/`: Flask REST controllers serving metrics, charts, and system state.
* `frontend/`: Interactive HTML/CSS/JS dashboard displaying live charts, security attack logs, and ML evaluations.
* `models/`: Persistent state JSON files and exported benchmark CSVs.
* `run.py`: Main application web server entry point.
* `run_benchmarks.py`: Automated benchmarking and chart generation suite.

## 🛡️ Security Demonstration

The frontend dashboard includes a **Forward Privacy Attack Log** panel. It demonstrates side-by-side what an attacker observing the server sees:
* **Without Forward Privacy:** Query tokens remain static; attackers can link new insertions back to historical searches.
* **With Forward Privacy (Proposed):** Search tokens are randomized using counter-based derivations, completely masking keyword relationships from honest-but-curious servers.

---
*Built for advanced research in Secure Healthcare Data Architectures and Searchable Encryption.*
