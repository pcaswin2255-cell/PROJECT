import os
import hashlib
import hmac
import json
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from typing import Dict, List, Set, Tuple

class KeyManager:
    """Manages cryptographic keys for the DSE scheme."""
    def __init__(self, master_key: bytes = None):
        if master_key is None:
            self.master_key = os.urandom(32) # 256-bit key
        else:
            self.master_key = master_key
            
        # Derive subkeys
        self.k_w = self._derive_key(b"kw") # Key for keyword PRF
        self.k_enc = self._derive_key(b"kenc") # Key for AES encryption
        self.k_addr = self._derive_key(b"kaddr") # Key for addressing

    def _derive_key(self, info: bytes) -> bytes:
        """HKDF-like key derivation using HMAC-SHA256."""
        h = hmac.new(self.master_key, info, hashlib.sha256)
        return h.digest()


def prf(key: bytes, data: bytes) -> bytes:
    """HMAC-SHA256 Pseudo-Random Function."""
    h = hmac.new(key, data, hashlib.sha256)
    return h.digest()


class AESEncryptor:
    """AES-256-GCM symmetric encryption."""
    def __init__(self, key: bytes):
        self.aesgcm = AESGCM(key)

    def encrypt(self, plaintext: bytes, associated_data: bytes = None) -> bytes:
        nonce = os.urandom(12) # 96-bit nonce for GCM
        ciphertext = self.aesgcm.encrypt(nonce, plaintext, associated_data)
        return nonce + ciphertext

    def decrypt(self, ciphertext: bytes, associated_data: bytes = None) -> bytes:
        nonce = ciphertext[:12]
        ct = ciphertext[12:]
        return self.aesgcm.decrypt(nonce, ct, associated_data)


class IndexEntry:
    """Encrypted ADD/DEL operation entry."""
    def __init__(self, op: str, doc_id: str):
        self.op = op # 'add' or 'del'
        self.doc_id = doc_id

    def to_bytes(self) -> bytes:
        return json.dumps({"op": self.op, "doc_id": self.doc_id}).encode('utf-8')

    @classmethod
    def from_bytes(cls, data: bytes) -> 'IndexEntry':
        d = json.loads(data.decode('utf-8'))
        return cls(d['op'], d['doc_id'])


class DSEScheme:
    """
    Dynamic Searchable Encryption (DSE) with Forward and Backward Privacy.
    Uses a counter-based approach for forward privacy (fresh addresses)
    and collects ADD/DEL operations for backward privacy (Type I).
    """
    def __init__(self):
        self.key_manager = KeyManager()
        self.encryptor = AESEncryptor(self.key_manager.k_enc)
        
        # Encrypted Database (EDB): Dictionary mapping Address -> Ciphertext
        self.edb: Dict[bytes, bytes] = {}
        
        # Keyword State: Mapping Keyword -> Counter (cnt_w)
        # In a real deployed system, this state is kept by the client.
        self.client_state: Dict[str, int] = {}

    def _get_addr(self, w: str, c: int) -> bytes:
        """Compute the address for a keyword and counter: addr = PRF(K_addr, w || c)."""
        data = (w + str(c)).encode('utf-8')
        return prf(self.key_manager.k_addr, data)

    def update(self, op: str, keyword: str, doc_id: str):
        """
        Generic update function for ADD and DEL.
        Forward Privacy: Uses monotonically increasing counter for new addresses.
        """
        if keyword not in self.client_state:
            self.client_state[keyword] = 0
            
        c = self.client_state[keyword]
        
        # 1. Compute address
        addr = self._get_addr(keyword, c)
        
        # 2. Create entry and encrypt
        entry = IndexEntry(op, doc_id)
        # Use PRF(K_w, w) as associated data (optional, for extra binding)
        kw_token = prf(self.key_manager.k_w, keyword.encode('utf-8'))
        ciphertext = self.encryptor.encrypt(entry.to_bytes(), kw_token)
        
        # 3. Store in EDB
        self.edb[addr] = ciphertext
        
        # 4. Increment counter (Forward Privacy)
        self.client_state[keyword] += 1

    def add(self, keyword: str, doc_id: str):
        """Add a document ID to a keyword index."""
        self.update('add', keyword, doc_id)

    def delete(self, keyword: str, doc_id: str):
        """Delete a document ID from a keyword index."""
        self.update('del', keyword, doc_id)

    def search(self, keyword: str) -> List[str]:
        """
        Search for a keyword.
        Backward Privacy (Type I): Collects all ADDs and DELs, computes Live(w) = ADD \ DEL.
        """
        if keyword not in self.client_state:
            return {
                "live_docs": [],
                "verification_proof": "N/A",
                "counter": 0,
                "added_docs": [],
                "deleted_docs": [],
                "addresses": []
            }

        max_c = self.client_state[keyword]
        kw_token = prf(self.key_manager.k_w, keyword.encode('utf-8'))
        
        added_docs: Set[str] = set()
        deleted_docs: Set[str] = set()

        # Generate search tokens for all counters 0..max_c-1
        addresses = []
        for c in range(max_c):
            addr = self._get_addr(keyword, c)
            addresses.append(addr.hex())
            
            if addr in self.edb:
                ciphertext = self.edb[addr]
                try:
                    plaintext = self.encryptor.decrypt(ciphertext, kw_token)
                    entry = IndexEntry.from_bytes(plaintext)
                    
                    if entry.op == 'add':
                        added_docs.add(entry.doc_id)
                    elif entry.op == 'del':
                        deleted_docs.add(entry.doc_id)
                except Exception as e:
                    # Decryption failed or invalid entry
                    print(f"Error decrypting entry at counter {c}: {e}")

        # Compute Live(w) = ADD(w) \ DEL(w)
        live_docs = added_docs - deleted_docs
        
        # Compute a verifiable search proof: H(w || token || EDB_addresses)
        proof_data = f"{keyword}|{kw_token.hex()}|" + "|".join(sorted(addresses))
        verification_proof = hashlib.sha256(proof_data.encode('utf-8')).hexdigest()
        
        return {
            "live_docs": list(live_docs),
            "verification_proof": verification_proof,
            "counter": max_c,
            "added_docs": list(added_docs),
            "deleted_docs": list(deleted_docs),
            "addresses": addresses
        }

    def get_stats(self) -> Dict:
        return {
            "total_edb_entries": len(self.edb),
            "total_keywords": len(self.client_state)
        }

    def save(self, filepath: str):
        """Save EDB, client state, and master key to disk."""
        data = {
            "master_key": self.key_manager.master_key.hex(),
            "client_state": self.client_state,
            "edb": {k.hex(): v.hex() for k, v in self.edb.items()}
        }
        with open(filepath, 'w') as f:
            json.dump(data, f)
            
    def load(self, filepath: str) -> bool:
        """Load EDB, client state, and master key from disk."""
        if not os.path.exists(filepath):
            return False
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)
            
            master_key_hex = data.get("master_key")
            if master_key_hex:
                self.key_manager = KeyManager(bytes.fromhex(master_key_hex))
                self.encryptor = AESEncryptor(self.key_manager.k_enc)
                
            self.client_state = data.get("client_state", {})
            self.edb = {bytes.fromhex(k): bytes.fromhex(v) for k, v in data.get("edb", {}).items()}
            return True
        except Exception as e:
            print(f"Error loading DSE state: {e}")
            return False
