"""
Downloads the llama.cpp model (Qwen3.5-0.8B) into ./models and checks that it loads.
Needs internet once. Run inside the SecureGaze folder with the venv active:
    python download_llm.py
"""
import os
import sys

repo, filename = "unsloth/Qwen3.5-0.8B-GGUF", "Qwen3.5-0.8B-Q4_K_M.gguf"
MIN_SIZE_MB = 300

try:
    from huggingface_hub import hf_hub_download
except ImportError:
    print("Missing package. Run:  pip install huggingface-hub")
    sys.exit(1)

os.makedirs("models", exist_ok=True)
target = os.path.join("models", filename)

if os.path.isfile(target):
    size_mb = os.path.getsize(target) / 1e6
    if size_mb < MIN_SIZE_MB:
        print(f"Existing file is incomplete ({size_mb:.1f} MB, expected > {MIN_SIZE_MB} MB). Deleting and redownloading.")
        os.remove(target)
    else:
        print(f"Already downloaded: {target} ({size_mb:.1f} MB)")

if not os.path.isfile(target):
    print(f"Downloading {repo}/{filename} (please wait)...")
    try:
        hf_hub_download(repo_id=repo, filename=filename, local_dir="models")
    except Exception as e:
        print("DOWNLOAD FAILED:", str(e)[:300])
        print("Check your internet, or download the file by hand from")
        print(f"https://huggingface.co/{repo}/tree/main  and put it in the models folder.")
        sys.exit(1)
    print("Downloaded:", target)

# Verification checks
if not os.path.isfile(target):
    print("VERIFICATION FAILED: Downloaded file does not exist.")
    sys.exit(1)

size_mb = os.path.getsize(target) / 1e6
if size_mb < MIN_SIZE_MB:
    print(f"VERIFICATION FAILED: File size {size_mb:.1f} MB is below minimum required size of {MIN_SIZE_MB} MB.")
    sys.exit(1)

try:
    with open(target, "rb") as f:
        magic = f.read(4)
    if magic != b"GGUF":
        print(f"VERIFICATION FAILED: Invalid file header {magic!r}. File may be an HTML error page or corrupted.")
        sys.exit(1)
except Exception as e:
    print(f"VERIFICATION FAILED: Could not read file header: {e}")
    sys.exit(1)

print("\nChecking that llama.cpp can load it...")
print(f"File size on disk: {size_mb:.0f} MB (valid GGUF format)")

try:
    import llama_cpp
    from llama_cpp import Llama
except Exception as e:
    print("llama-cpp-python is not installed for this Python:", e)
    sys.exit(1)

print("llama-cpp-python version:", getattr(llama_cpp, "__version__", "?"))

try:
    Llama(model_path=target, n_ctx=512, verbose=False)
    print(f"SUCCESS: {filename} loads fine. You can run main.py now.")
except Exception as e:
    print(f"COULD NOT LOAD {filename}: {str(e)[:200]}")
    print("\nShowing the real reason from llama.cpp (read the lines just below):")
    print("-" * 60)
    try:
        Llama(model_path=target, n_ctx=512, verbose=True)
    except Exception:
        pass
    print("-" * 60)
    sys.exit(1)
