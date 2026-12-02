import os
import kagglehub

print("Downloading new dataset: chanhainguyen/mimic-iii...")
path = kagglehub.dataset_download("chanhainguyen/mimic-iii")
print("Dataset downloaded to path:", path)
print("Files in dataset directory:")
for root, dirs, files in os.walk(path):
    for f in files:
        full_p = os.path.join(root, f)
        print(os.path.relpath(full_p, path), f"({os.path.getsize(full_p)} bytes)")
