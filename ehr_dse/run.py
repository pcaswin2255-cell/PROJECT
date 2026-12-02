import os
import sys

# Ensure the backend module is in path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from backend.api.app import app

if __name__ == "__main__":
    print("==================================================")
    print("DSE-EHR System Starting...")
    print("Dynamic Searchable Encryption | Redactable Blockchain | ML")
    print("==================================================")
    app.run(host="0.0.0.0", port=5000, debug=True)
