// Navigation Logic
document.querySelectorAll('.nav-item').forEach(item => {
    item.addEventListener('click', function(e) {
        e.preventDefault();
        
        // Remove active from all nav items and views
        document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
        document.querySelectorAll('.view-section').forEach(v => v.classList.remove('active'));
        
        // Add active to clicked item and corresponding view
        this.classList.add('active');
        const targetId = this.getAttribute('data-target');
        document.getElementById(targetId).classList.add('active');
        
        // Update page title
        document.getElementById('page-title').innerText = this.innerText.trim();
        
        // Specific view logic
        if(targetId === 'patients') loadPatients();
        if(targetId === 'blockchain') loadBlockchain();
        if(targetId === 'policies-view') loadSmartPolicies();
        if(targetId === 'performance-view') loadPerformanceCharts();
        if(targetId === 'ml-analytics') loadFlaggedAnomalies();
    });
});

// Modal Logic
function showAddPatientModal() {
    if (currentRole !== "Doctor") {
        alert("Access Denied: Only Doctor (Admin) accounts possess the cryptographic authorization keys to index and encrypt new patient records.");
        return;
    }
    document.getElementById('addPatientModal').style.display = 'flex';
}

function showRedactModal() {
    if (!canRedact) {
        alert("Access Denied: Your active role clearance level (Nurse/Researcher) is insufficient to execute Chameleon hash data redactions.");
        return;
    }
    document.getElementById('redactModal').style.display = 'flex';
}

function openLoginModal() {
    document.getElementById('loginModal').style.display = 'flex';
}

function closeModal(id) {
    document.getElementById(id).style.display = 'none';
}

window.onclick = function(event) {
    if (event.target.classList.contains('modal')) {
        event.target.style.display = 'none';
    }
}

// Role Management & Mock Authentication
let currentRole = "Doctor";
let canRedact = true;
let activeUsername = "doctor_admin";

async function submitLogin() {
    const username = document.getElementById('login_username').value;
    const password = document.getElementById('login_password').value;
    
    try {
        const res = await fetch('/api/auth/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password })
        });
        
        const data = await res.json();
        
        if (res.ok && data.status === "authenticated") {
            // Update auth state
            currentRole = data.user_metadata.role;
            canRedact = data.user_metadata.can_redact;
            activeUsername = username;
            
            // Update UI elements
            document.getElementById('active-role-display').innerText = data.user_metadata.role_display;
            document.getElementById('active-user-display').innerText = username;
            
            // Avatar initials helper
            const initials = username === "doctor_admin" ? "DA" : (username === "nurse_staff" ? "NS" : "RA");
            document.getElementById('active-user-avatar').innerText = initials;
            
            const badge = document.getElementById('current-search-role');
            if (badge) {
                badge.innerText = currentRole;
            }
            
            alert(`Authentication Successful! Welcome back, ${data.user_metadata.role_display}.`);
            closeModal('loginModal');
            document.getElementById('login_password').value = '';
            
            // Refresh dependent views
            loadSmartPolicies();
        } else {
            alert("Authentication Failed: " + data.message);
        }
    } catch (e) {
        console.error("Error logging in", e);
        alert("Server communication error occurred during login.");
    }
}

// API Calls & Status
async function fetchStatus() {
    try {
        const res = await fetch('/api/status');
        const data = await res.json();
        
        document.getElementById('stat-patients').innerText = data.total_patients;
        document.getElementById('stat-dse-entries').innerText = data.dse_stats.total_edb_entries;
        document.getElementById('stat-blocks').innerText = data.blockchain_height;
        
        // Fetch Chart Data
        const chartRes = await fetch('/api/stats/charts');
        const chartData = await chartRes.json();
        renderCharts(chartData);
        
    } catch (e) {
        console.error("Error fetching status", e);
    }
}

let riskChartInstance = null;
let anomalyChartInstance = null;

function renderCharts(data) {
    const riskCtx = document.getElementById('riskChart');
    const anomCtx = document.getElementById('anomalyChart');
    
    if (riskCtx && !riskChartInstance) {
        riskChartInstance = new Chart(riskCtx, {
            type: 'doughnut',
            data: {
                labels: ['Low Risk', 'Medium Risk', 'High Risk'],
                datasets: [{
                    data: [data.risk_distribution.Low || 0, data.risk_distribution.Medium || 0, data.risk_distribution.High || 0],
                    backgroundColor: ['#10b981', '#f59e0b', '#ef4444'],
                    borderWidth: 0,
                    hoverOffset: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { position: 'bottom', labels: { color: '#94a3b8' } } }
            }
        });
    }
    
    if (anomCtx && !anomalyChartInstance) {
        anomalyChartInstance = new Chart(anomCtx, {
            type: 'bar',
            data: {
                labels: Array.from({length: 24}, (_, i) => `${i}:00`),
                datasets: [{
                    label: 'Anomalous Activity Hits',
                    data: data.anomaly_trends,
                    backgroundColor: 'rgba(6, 182, 212, 0.4)',
                    borderColor: '#06b6d4',
                    borderWidth: 1,
                    borderRadius: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: { beginAtZero: true, grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#64748b' } },
                    x: { grid: { display: false }, ticks: { color: '#64748b', maxTicksLimit: 12 } }
                },
                plugins: { legend: { display: false } }
            }
        });
    }
}

// Load Patients Records
async function loadPatients() {
    try {
        const res = await fetch('/api/patients');
        const patients = await res.json();
        
        const tbody = document.getElementById('patients-table-body');
        tbody.innerHTML = '';
        
        patients.forEach(p => {
            const riskClass = p.risk_label === 'High' ? 'text-danger' : (p.risk_label === 'Medium' ? 'text-warning' : 'text-success');
            const diagBadges = p.diagnoses.map(d => `<span class="diagnosis-badge">${d}</span>`).join('');
            
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td>${p.id}</td>
                <td style="font-weight:600; color:var(--accent);">${p.name}</td>
                <td>${p.age}</td>
                <td>${diagBadges || 'None'}</td>
                <td class="${riskClass} font-weight-bold" style="font-weight:700;">${p.risk_label}</td>
                <td>
                    <button class="btn btn-icon" onclick="deletePatient('${p.id}')" title="Delete">
                        <i class="fa-solid fa-trash-can"></i>
                    </button>
                </td>
            `;
            tbody.appendChild(tr);
        });
    } catch (e) {
        console.error("Error loading patients", e);
    }
}

async function submitAddPatient() {
    const pId = document.getElementById('add_id').value;
    const name = document.getElementById('add_name').value;
    const age = parseInt(document.getElementById('add_age').value);
    const diagnosesRaw = document.getElementById('add_diagnoses').value;
    
    const diagnoses = diagnosesRaw.split(',').map(d => d.trim()).filter(d => d.length > 0);
    
    const patientData = {
        id: pId,
        name: name,
        age: age,
        diagnoses: diagnoses,
        glucose: 100,
        hba1c: 5.5,
        systolic_bp: 120,
        diastolic_bp: 80,
        creatinine: 0.9,
        hemoglobin: 14.0
    };
    
    try {
        const res = await fetch('/api/patients', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(patientData)
        });
        
        if (res.ok) {
            closeModal('addPatientModal');
            loadPatients();
            fetchStatus();
            alert("Patient added and encrypted in blockchain successfully!");
        }
    } catch (e) {
        console.error("Error adding patient", e);
        alert("Failed to add patient.");
    }
}

async function deletePatient(id) {
    if(confirm(`Are you sure you want to delete patient ${id}? This will execute backward privacy deletion.`)) {
        try {
            const res = await fetch(`/api/patients/${id}/delete`, { method: 'POST' });
            if (res.ok) {
                loadPatients();
                fetchStatus();
            }
        } catch (e) {
            console.error("Error deleting patient", e);
        }
    }
}

// Verifiable Search
async function performSearch() {
    const kw = document.getElementById('keyword-search').value;
    if (!kw) return;
    
    try {
        const res = await fetch('/api/search', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-User-Role': currentRole
            },
            body: JSON.stringify({keyword: kw})
        });
        
        const data = await res.json();
        
        const container = document.getElementById('search-results-container');
        const tbody = document.getElementById('search-results-body');
        
        container.style.display = 'block';
        tbody.innerHTML = '';
        
        if (!res.ok) {
            // Handle Access Policy Denial (ABAC rejection)
            tbody.innerHTML = `<tr><td colspan="3" class="text-danger text-center" style="font-weight:600;"><i class="fa-solid fa-ban"></i> Access Denied: ${data.error}</td></tr>`;
            document.getElementById('verification-panel').className = "verification-badge text-danger";
            document.getElementById('verification-panel').style.borderColor = "var(--danger)";
            document.getElementById('verification-panel').innerHTML = `<i class="fa-solid fa-circle-xmark"></i> Smart Contract Blocked`;
            document.getElementById('search-latency-val').innerText = "0.000";
            return;
        }
        
        // Show proof of verification
        document.getElementById('verification-panel').className = "verification-badge text-success";
        document.getElementById('verification-panel').style.borderColor = "";
        document.getElementById('verification-panel').innerHTML = `<i class="fa-solid fa-certificate"></i> Verified Search: <span id="verification-hash">${data.verification_proof.substring(0,16)}...</span>`;
        document.getElementById('search-latency-val').innerText = data.latency_ms.toFixed(3);
        
        // Render Cryptographic Privacy Proof Details
        document.getElementById('proof-counter').innerText = data.counter;
        
        const addrDiv = document.getElementById('proof-addresses');
        if (data.addresses && data.addresses.length > 0) {
            addrDiv.innerHTML = data.addresses.map((a, idx) => `<div style="margin-bottom:3px;"><span style="color:var(--accent);">addr_${idx}:</span> ${a}</div>`).join('');
        } else {
            addrDiv.innerHTML = 'None';
        }
        
        document.getElementById('proof-added').innerText = data.added_docs.length > 0 ? `{ ${data.added_docs.join(', ')} }` : 'None';
        document.getElementById('proof-deleted').innerText = data.deleted_docs.length > 0 ? `{ ${data.deleted_docs.join(', ')} }` : 'None';
        
        const liveIds = data.results.map(r => r.id);
        document.getElementById('proof-live').innerText = liveIds.length > 0 ? `{ ${liveIds.join(', ')} }` : '{}';
        
        if (data.results && data.results.length > 0) {
            data.results.forEach(p => {
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td>${p.id}</td>
                    <td style="font-weight:600; color:var(--accent);">${p.name}</td>
                    <td>
                        <button class="btn btn-secondary btn-sm" onclick="alert('Decrypted Record Data:\\n' + JSON.stringify(${JSON.stringify(p).replace(/"/g, '&quot;')}, null, 2))">
                            Decrypted Plaintext
                        </button>
                    </td>
                `;
                tbody.appendChild(tr);
            });
        } else {
            tbody.innerHTML = '<tr><td colspan="3" class="text-center">No active records found. (Backward privacy filtered deleted entries)</td></tr>';
        }
    } catch (e) {
        console.error("Error searching", e);
    }
}

// Smart Policies Manager
async function loadSmartPolicies() {
    try {
        const res = await fetch('/api/blockchain/policies');
        const policies = await res.json();
        
        const container = document.getElementById('policies-container');
        container.innerHTML = '';
        
        for (const [role, kws] of Object.entries(policies)) {
            const isCurrent = role === currentRole ? 'border-color:var(--accent); background:rgba(6, 182, 212, 0.05);' : '';
            
            const badges = kws.map(kw => `<span class="policy-token-badge">${kw}</span>`).join(' ');
            
            const div = document.createElement('div');
            div.className = 'policy-item';
            div.style = isCurrent;
            div.innerHTML = `
                <div>
                    <span class="policy-role">${role}</span>
                    <span style="font-size:0.8rem; color:var(--text-muted); margin-left:10px;">(Policy Rule)</span>
                </div>
                <div class="policy-tokens">
                    ${badges || '<span class="text-danger" style="font-size:0.75rem;">None</span>'}
                </div>
            `;
            container.appendChild(div);
        }
    } catch (e) {
        console.error("Error loading policies", e);
    }
}

async function updateSmartPolicy() {
    if (currentRole !== "Doctor") {
        alert("Access Denied: Only Doctor (Admin) accounts possess authorization to modify blockchain-enforced Smart Contract access policy rules.");
        return;
    }
    const role = document.getElementById('policy-role-select').value;
    const kwsRaw = document.getElementById('policy-keywords-input').value;
    const keywords = kwsRaw.split(',').map(k => k.trim()).filter(k => k.length > 0);
    
    try {
        const res = await fetch('/api/blockchain/policies', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({role, keywords})
        });
        
        if (res.ok) {
            loadSmartPolicies();
            alert(`Smart Contract access policy for '${role}' updated successfully!`);
        }
    } catch (e) {
        console.error("Error updating policy", e);
    }
}

// Load Redactable Blockchain Ledger
async function loadBlockchain() {
    try {
        const res = await fetch('/api/blockchain');
        const blocks = await res.json();
        
        const container = document.getElementById('blockchain-blocks');
        container.innerHTML = '';
        
        blocks.forEach(b => {
            let txHtml = 'No transactions committed.';
            if (b.transactions.length > 0) {
                txHtml = '<ul style="list-style:none; margin-top:10px; font-size:0.85rem;">';
                b.transactions.forEach((tx, idx) => {
                    const redactedClass = tx.action === 'REDACTED' ? 'text-danger' : 'text-success';
                    txHtml += `
                        <li style="margin-bottom: 5px; padding: 10px; background: rgba(0,0,0,0.3); border-radius: 8px; border:1px solid var(--border);">
                            <strong>Tx ${idx}:</strong> [Patient ID: ${tx.patient_id}] 
                            <span class="${redactedClass}" style="font-weight:700; margin-left:10px;">${tx.action}</span> - 
                            <span style="font-family:monospace; color:#888;">
                                ${tx.data.length > 50 ? tx.data.substring(0,50) + '...' : tx.data}
                            </span>
                        </li>
                    `;
                });
                txHtml += '</ul>';
            }
            
            const blockEl = document.createElement('div');
            blockEl.className = 'block';
            blockEl.innerHTML = `
                <div class="block-header">
                    <h3>Block #${b.index}</h3>
                    <span style="font-size:0.8rem; color:var(--text-muted)">Proof Nonce: ${b.nonce}</span>
                </div>
                <div style="margin-bottom: 10px;">
                    <div style="font-size:0.75rem; color:var(--text-muted)">Chameleon Block Hash</div>
                    <div class="block-hash">${b.hash}</div>
                </div>
                <div style="margin-bottom: 10px;">
                    <div style="font-size:0.75rem; color:var(--text-muted)">Previous Link Hash</div>
                    <div class="block-hash">${b.prev_hash}</div>
                </div>
                <div>
                    <div style="font-size:0.75rem; color:var(--text-muted)">Merkle Root & Chameleon Randomness: <span style="color:var(--accent); font-family:monospace;">r = ${b.r}</span></div>
                    ${txHtml}
                </div>
            `;
            container.appendChild(blockEl);
        });
    } catch (e) {
        console.error("Error loading chain", e);
    }
}

async function verifyChain() {
    try {
        const res = await fetch('/api/blockchain/verify');
        const data = await res.json();
        
        const integrityEl = document.getElementById('stat-integrity');
        if (data.is_valid) {
            alert("Cryptographic Audit Successful: Blockchain is valid. Merkle trees and Chameleon Hashes match exactly!");
            integrityEl.innerText = "Validated";
            integrityEl.className = "text-success";
        } else {
            alert("ALERT: Blockchain integrity verification failed! Unauthorized block modification detected.");
            integrityEl.innerText = "Audit Failed";
            integrityEl.className = "text-danger";
        }
    } catch (e) {
        console.error("Error verifying chain", e);
    }
}

async function submitRedact() {
    const blockIdx = parseInt(document.getElementById('redact_block_idx').value);
    const txIdx = parseInt(document.getElementById('redact_tx_idx').value);
    const trapdoor = document.getElementById('redact_trapdoor').value;
    
    try {
        const res = await fetch('/api/blockchain/redact', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                block_index: blockIdx,
                tx_index: txIdx,
                trapdoor_key: trapdoor
            })
        });
        
        const data = await res.json();
        if (res.ok) {
            alert("Block redacted successfully using Chameleon Hash collision! The PoW chain remains valid.");
            closeModal('redactModal');
            loadBlockchain();
        } else {
            alert("Redaction failed: " + data.error);
        }
    } catch (e) {
        console.error("Error redacting", e);
    }
}

// Performance Metrics Graphs
let perfChartInstance = null;
let miningChartInstance = null;

async function loadPerformanceCharts() {
    try {
        const res = await fetch('/api/stats/extended_performance');
        const data = await res.json();
        
        // Populate Overhead Table
        const overheadTbody = document.getElementById('metrics-overhead-body');
        if (overheadTbody) {
            overheadTbody.innerHTML = '';
            data.performance_metrics.forEach(row => {
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td><strong>${row.Dataset_Size} records</strong></td>
                    <td>${row.Encrypt_ms} ms</td>
                    <td>${row.Search_ms} ms</td>
                    <td>${row.Insert_ms} ms</td>
                    <td>${row.Delete_ms} ms</td>
                    <td>${row.Blockchain_Write_ms} ms</td>
                    <td style="color:var(--accent); font-weight:600;">${row.Memory_MB} MB</td>
                    <td style="color:var(--warning);">${row.CPU_Percent}%</td>
                `;
                overheadTbody.appendChild(tr);
            });
        }
        
        // Populate Modes Table
        const modesTbody = document.getElementById('metrics-modes-body');
        if (modesTbody) {
            modesTbody.innerHTML = '';
            data.mode_comparison.forEach(row => {
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td><strong>${row.Size}</strong></td>
                    <td>${row.Mode_1_Baseline_SSE} ms</td>
                    <td style="color:var(--accent); font-weight:600;">${row.Mode_2_DSE} ms</td>
                    <td>${row.Mode_3_DSE_Blockchain} ms</td>
                    <td style="color:var(--success); font-weight:700;">${row.Mode_4_Proposed} ms</td>
                `;
                modesTbody.appendChild(tr);
            });
        }
    } catch (e) {
        console.error("Error loading performance charts and tables", e);
    }
}

// Anomaly Auditor
async function checkAnomaly() {
    const data = {
        hour_of_day: parseInt(document.getElementById('anom_hour').value),
        day_of_week: parseInt(document.getElementById('anom_day').value),
        access_count: parseInt(document.getElementById('anom_count').value),
        session_duration: parseInt(document.getElementById('anom_dur').value),
        actor_type: parseInt(document.getElementById('anom_actor').value)
    };
    
    try {
        const res = await fetch('/api/ml/anomaly', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(data)
        });
        
        const result = await res.json();
        const resDiv = document.getElementById('anomaly-result');
        resDiv.style.display = 'block';
        
        if (result.is_anomaly) {
            resDiv.innerHTML = `
                <div style="padding:15px; border-radius:12px; background:rgba(239, 68, 68, 0.15); border:1px solid var(--danger);">
                    <h4 class="text-danger" style="font-weight:700;"><i class="fa-solid fa-triangle-exclamation"></i> Security Anomaly Detected!</h4>
                    <p style="font-size:0.85rem; margin-top:5px; color:#fca5a5;">The audit log matches anomalous access pattern profiles (Isolation Forest Classification).</p>
                    <p style="font-size:0.8rem; margin-top:5px; color:#f87171;">Isolation Anomaly Score: ${result.anomaly_score.toFixed(4)}</p>
                </div>
            `;
        } else {
            resDiv.innerHTML = `
                <div style="padding:15px; border-radius:12px; background:rgba(16, 185, 129, 0.15); border:1px solid var(--success);">
                    <h4 class="text-success" style="font-weight:700;"><i class="fa-solid fa-shield-halved"></i> Access Profile Validated</h4>
                    <p style="font-size:0.85rem; margin-top:5px; color:#6ee7b7;">The audited clinician access profile falls within standard historical bounds.</p>
                    <p style="font-size:0.8rem; margin-top:5px; color:#34d399;">Isolation Anomaly Score: ${result.anomaly_score.toFixed(4)}</p>
                </div>
            `;
        }
    } catch (e) {
        console.error("Error checking anomaly", e);
    }
}

async function loadFlaggedAnomalies() {
    try {
        const res = await fetch('/api/ml/anomalies');
        const data = await res.json();
        
        const tbody = document.getElementById('flagged-anomalies-body');
        tbody.innerHTML = '';
        
        if (data.length === 0) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center">No anomalies detected in historic logs.</td></tr>';
        } else {
            const actorTypes = {0: "Doctor", 1: "Nurse", 2: "Researcher", 3: "External"};
            data.forEach(log => {
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td><span style="font-family:monospace; color:var(--text-muted);">${log.log_id}</span></td>
                    <td style="font-weight:600;">${log.target_patient}</td>
                    <td>${log.hour_of_day}:00</td>
                    <td>${log.access_count} records</td>
                    <td>${log.session_duration} mins</td>
                    <td><span class="policy-token-badge" style="background:rgba(239, 68, 68, 0.1); color:var(--danger); border-color:rgba(239, 68, 68, 0.2);">${actorTypes[log.actor_type] || "Unknown"}</span></td>
                    <td style="font-family:monospace; font-weight:700; color:var(--danger);">${log.anomaly_score.toFixed(4)}</td>
                `;
                tbody.appendChild(tr);
            });
        }
        
        // Fetch and Populate ML Model Metrics
        const extRes = await fetch('/api/stats/extended_performance');
        const extData = await extRes.json();
        const mlTbody = document.getElementById('ml-metrics-table-body');
        if (mlTbody) {
            mlTbody.innerHTML = '';
            extData.ml_metrics.forEach(row => {
                const f1Val = row['F1-Score'] || row['F1_Score'] || row['F1-score'] || '0.0';
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td style="font-weight:600; color:var(--accent);">${row.Model}</td>
                    <td style="font-weight:700; color:var(--success);">${(parseFloat(row.Accuracy)*100).toFixed(2)}%</td>
                    <td>${(parseFloat(row.Precision)*100).toFixed(2)}%</td>
                    <td>${(parseFloat(row.Recall)*100).toFixed(2)}%</td>
                    <td style="font-weight:600;">${(parseFloat(f1Val)*100).toFixed(2)}%</td>
                `;
                mlTbody.appendChild(tr);
            });
        }
    } catch (e) {
        console.error("Error loading flagged anomalies and ML metrics", e);
    }
}

// Init
window.onload = () => {
    fetchStatus();
};
