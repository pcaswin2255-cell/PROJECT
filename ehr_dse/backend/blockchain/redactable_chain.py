import hashlib
import json
import time
from typing import List, Dict, Any, Optional

class ChameleonHash:
    """
    Simplified Chameleon Hash implementation for simulation purposes.
    In a real system, this would use discrete logarithms or RSA (e.g., g^m * h^r mod p).
    Here, we simulate the trapdoor property:
    - We combine content with a 'randomness' string (r).
    - H(m, r) = SHA256(m || r).
    - Trapdoor holder can compute a new r' for a new m' such that H(m', r') = H(m, r).
    - Since we are simulating, we just store collisions in a trusted dictionary if the trapdoor is used.
    """
    def __init__(self):
        self._collisions = {} # Simulates trapdoor mapping: target_hash -> (m', r')
        self.trapdoor_key = "secret_trapdoor_key_for_admin"

    def hash(self, message: str, r: str) -> str:
        """Compute the chameleon hash."""
        # Check if a collision was explicitly set for this message+r combo
        key = f"{message}|{r}"
        if key in self._collisions:
            return self._collisions[key]
            
        data = f"{message}{r}".encode('utf-8')
        return hashlib.sha256(data).hexdigest()

    def find_collision(self, old_msg: str, old_r: str, new_msg: str, new_r: str, trapdoor: str):
        """
        Simulate using the trapdoor to find a collision.
        In real math, we'd compute new_r from (old_msg, old_r, new_msg, trapdoor).
        Here, we just record that H(new_msg, new_r) should equal H(old_msg, old_r).
        """
        if trapdoor != self.trapdoor_key:
            raise ValueError("Invalid trapdoor key!")
            
        target_hash = self.hash(old_msg, old_r)
        
        # Simulate that hashing new_msg and new_r results in target_hash
        self._collisions[f"{new_msg}|{new_r}"] = target_hash
        return True


class Transaction:
    def __init__(self, patient_id: str, action: str, data: str, timestamp: float = None):
        self.patient_id = patient_id
        self.action = action # e.g., 'ADD', 'UPDATE', 'DELETE'
        self.data = data # Encrypted data or metadata
        self.timestamp = timestamp or time.time()

    def to_dict(self) -> Dict:
        return {
            "patient_id": self.patient_id,
            "action": self.action,
            "data": self.data,
            "timestamp": self.timestamp
        }
        
    def __str__(self):
        return json.dumps(self.to_dict(), sort_keys=True)


class MerkleTree:
    @staticmethod
    def build(transactions: List[Transaction]) -> str:
        if not transactions:
            return ""
        
        hashes = [hashlib.sha256(str(tx).encode()).hexdigest() for tx in transactions]
        
        while len(hashes) > 1:
            if len(hashes) % 2 != 0:
                hashes.append(hashes[-1]) # Duplicate last element if odd
                
            new_hashes = []
            for i in range(0, len(hashes), 2):
                combined = (hashes[i] + hashes[i+1]).encode()
                new_hashes.append(hashlib.sha256(combined).hexdigest())
            hashes = new_hashes
            
        return hashes[0]


class BlockHeader:
    def __init__(self, index: int, prev_hash: str, merkle_root: str, timestamp: float, nonce: int = 0):
        self.index = index
        self.prev_hash = prev_hash
        self.merkle_root = merkle_root
        self.timestamp = timestamp
        self.nonce = nonce

    def to_string(self) -> str:
        return f"{self.index}{self.prev_hash}{self.merkle_root}{self.timestamp}{self.nonce}"


class Block:
    def __init__(self, header: BlockHeader, transactions: List[Transaction], r: str = "initial_r"):
        self.header = header
        self.transactions = transactions
        self.r = r # Randomness for Chameleon Hash
        self.hash = "" # Will be set by miner
        
    def compute_hash(self, cham_hash: ChameleonHash) -> str:
        """Hash the block using Chameleon Hash on the header + transactions."""
        tx_data = json.dumps([tx.to_dict() for tx in self.transactions], sort_keys=True)
        message = self.header.to_string() + tx_data
        return cham_hash.hash(message, self.r)
        
    def to_dict(self) -> Dict:
        return {
            "index": self.header.index,
            "prev_hash": self.header.prev_hash,
            "merkle_root": self.header.merkle_root,
            "timestamp": self.header.timestamp,
            "nonce": self.header.nonce,
            "transactions": [tx.to_dict() for tx in self.transactions],
            "r": self.r,
            "hash": self.hash
        }


class RedactableBlockchain:
    def __init__(self, difficulty: int = 2):
        self.chain: List[Block] = []
        self.pending_transactions: List[Transaction] = []
        self.difficulty = difficulty
        self.cham_hash = ChameleonHash()
        
        # Simulated Smart Contract Access Policies
        self.access_policies = {
            "Doctor": ["*"], # Access to all keywords
            "Nurse": ["diabetes", "hypertension", "glucose", "hba1c"], # Restricted keywords
            "Researcher": ["diabetes", "pneumonia", "asthma", "obesity"] # Research-only keywords
        }
        
        # Create genesis block
        self._create_genesis_block()

    def _create_genesis_block(self):
        header = BlockHeader(0, "0", "", time.time())
        genesis_block = Block(header, [])
        genesis_block.hash = self._mine_block(genesis_block)
        self.chain.append(genesis_block)

    def add_transaction(self, tx: Transaction):
        self.pending_transactions.append(tx)

    def _mine_block(self, block: Block) -> str:
        target = "0" * self.difficulty
        while True:
            current_hash = block.compute_hash(self.cham_hash)
            if current_hash.startswith(target):
                return current_hash
            block.header.nonce += 1

    def mine_pending_transactions(self) -> Block:
        if not self.pending_transactions:
            return None
            
        prev_block = self.chain[-1]
        merkle_root = MerkleTree.build(self.pending_transactions)
        
        header = BlockHeader(
            index=prev_block.header.index + 1,
            prev_hash=prev_block.hash,
            merkle_root=merkle_root,
            timestamp=time.time()
        )
        
        new_block = Block(header, self.pending_transactions.copy())
        new_block.hash = self._mine_block(new_block)
        
        self.chain.append(new_block)
        self.pending_transactions = []
        
        return new_block

    def redact_block(self, block_index: int, tx_index: int, new_data: str, trapdoor: str) -> bool:
        """
        Redact a transaction in a block (GDPR Article 17).
        Replaces the transaction data, computes a new randomness 'r',
        and uses the Chameleon Hash trapdoor to ensure the block's hash remains unchanged.
        """
        if block_index <= 0 or block_index >= len(self.chain):
            return False
            
        block = self.chain[block_index]
        if tx_index < 0 or tx_index >= len(block.transactions):
            return False
            
        # Get old message and r
        old_tx_data = json.dumps([tx.to_dict() for tx in block.transactions], sort_keys=True)
        old_message = block.header.to_string() + old_tx_data
        old_r = block.r
        expected_hash = block.hash
        
        # Modify the transaction (Redaction)
        block.transactions[tx_index].data = new_data
        block.transactions[tx_index].action = "REDACTED"
        
        # New message
        new_tx_data = json.dumps([tx.to_dict() for tx in block.transactions], sort_keys=True)
        new_message = block.header.to_string() + new_tx_data
        
        # We need a new 'r'
        new_r = hashlib.sha256(f"redacted_{time.time()}".encode()).hexdigest()
        
        # Use trapdoor to force collision: H(new_message, new_r) == expected_hash
        try:
            self.cham_hash.find_collision(old_message, old_r, new_message, new_r, trapdoor)
        except ValueError:
            # Trapdoor failed
            return False
            
        # Update block with new r and recalculate Merkle root
        block.r = new_r
        block.header.merkle_root = MerkleTree.build(block.transactions)
        
        # Verify the hash hasn't changed (Chain integrity preserved)
        assert block.compute_hash(self.cham_hash) == expected_hash
        
        return True

    def is_chain_valid(self) -> bool:
        for i in range(1, len(self.chain)):
            current_block = self.chain[i]
            prev_block = self.chain[i-1]
            
            # Check hash
            if current_block.hash != current_block.compute_hash(self.cham_hash):
                return False
                
            # Check chain link
            if current_block.header.prev_hash != prev_block.hash:
                return False
                
            # Check PoW
            if not current_block.hash.startswith("0" * self.difficulty):
                return False
                
        return True

    def save(self, filepath: str):
        """Save the blockchain, Chameleon Hash collisions, and access policies to a JSON file."""
        data = {
            "difficulty": self.difficulty,
            "chain": [block.to_dict() for block in self.chain],
            "collisions": self.cham_hash._collisions,
            "access_policies": self.access_policies
        }
        import os
        os.makedirs(os.path.dirname(filepath) or '.', exist_ok=True)
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
            
    def load(self, filepath: str) -> bool:
        """Load the blockchain, Chameleon Hash collisions, and access policies from a JSON file."""
        import os
        if not os.path.exists(filepath):
            return False
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)
                
            self.difficulty = data.get("difficulty", 2)
            self.cham_hash._collisions = data.get("collisions", {})
            self.access_policies = data.get("access_policies", {
                "Doctor": ["*"],
                "Nurse": ["diabetes", "hypertension", "glucose", "hba1c"],
                "Researcher": ["diabetes", "pneumonia", "asthma", "obesity"]
            })
            chain_data = data.get("chain", [])
            
            if not chain_data:
                return False
                
            self.chain = []
            for b_data in chain_data:
                header = BlockHeader(
                    index=b_data["index"],
                    prev_hash=b_data["prev_hash"],
                    merkle_root=b_data["merkle_root"],
                    timestamp=b_data["timestamp"],
                    nonce=b_data["nonce"]
                )
                
                transactions = []
                for tx_data in b_data.get("transactions", []):
                    tx = Transaction(
                        patient_id=tx_data["patient_id"],
                        action=tx_data["action"],
                        data=tx_data["data"],
                        timestamp=tx_data["timestamp"]
                    )
                    transactions.append(tx)
                    
                block = Block(header, transactions, r=b_data.get("r", "initial_r"))
                block.hash = b_data.get("hash", "")
                self.chain.append(block)
                
            return True
        except Exception as e:
            print(f"Error loading blockchain: {e}")
            return False
