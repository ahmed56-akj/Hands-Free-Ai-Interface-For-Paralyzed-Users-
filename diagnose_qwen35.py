import os
import sys
import struct

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

_project_dir = os.path.dirname(os.path.abspath(__file__))
model_path = os.path.join(_project_dir, "models", "Qwen3.5-0.8B-Q4_K_M.gguf")

print("==================================================")
print(" Qwen3.5 Model Load & Architecture Diagnostic     ")
print("==================================================")
print(f"Model path: {model_path}")
print(f"File exists: {os.path.isfile(model_path)}")
if os.path.isfile(model_path):
    print(f"File size: {os.path.getsize(model_path) / 1e6:.1f} MB")

# 1. Read GGUF Header and Metadata
print("\n--- GGUF Header Inspection ---")
try:
    with open(model_path, "rb") as f:
        magic = f.read(4)
        print(f"Magic: {magic} (Valid: {magic == b'GGUF'})")
        version = struct.unpack("<I", f.read(4))[0]
        print(f"GGUF Version: {version}")
        tensor_count = struct.unpack("<Q", f.read(8))[0]
        metadata_kv_count = struct.unpack("<Q", f.read(8))[0]
        print(f"Tensor count: {tensor_count}")
        print(f"Metadata KV count: {metadata_kv_count}")

        # Parse key-value pairs to find architecture
        # GGUF KV: string key, uint32 value_type, then value
        def read_str():
            str_len = struct.unpack("<Q", f.read(8))[0]
            return f.read(str_len).decode("utf-8", errors="replace")

        metadata = {}
        GGUF_TYPE_UINT8 = 0
        GGUF_TYPE_INT8 = 1
        GGUF_TYPE_UINT16 = 2
        GGUF_TYPE_INT16 = 3
        GGUF_TYPE_UINT32 = 4
        GGUF_TYPE_INT32 = 5
        GGUF_TYPE_FLOAT32 = 6
        GGUF_TYPE_BOOL = 7
        GGUF_TYPE_STRING = 8
        GGUF_TYPE_ARRAY = 9
        GGUF_TYPE_UINT64 = 10
        GGUF_TYPE_INT64 = 11
        GGUF_TYPE_FLOAT64 = 12

        for _ in range(min(metadata_kv_count, 50)):
            key = read_str()
            val_type = struct.unpack("<I", f.read(4))[0]
            if val_type == GGUF_TYPE_STRING:
                val = read_str()
                metadata[key] = val
            elif val_type == GGUF_TYPE_UINT32:
                val = struct.unpack("<I", f.read(4))[0]
                metadata[key] = val
            elif val_type == GGUF_TYPE_INT32:
                val = struct.unpack("<i", f.read(4))[0]
                metadata[key] = val
            elif val_type == GGUF_TYPE_UINT64:
                val = struct.unpack("<Q", f.read(8))[0]
                metadata[key] = val
            elif val_type == GGUF_TYPE_BOOL:
                val = struct.unpack("<?", f.read(1))[0]
                metadata[key] = val
            else:
                break

        print("General Metadata:")
        for k, v in metadata.items():
            if any(term in k for term in ["general.", "qwen", "architecture"]):
                print(f"  {k} = {v}")
except Exception as e:
    print(f"Metadata read error: {e}")

# 2. Inspect llama-cpp-python installation
print("\n--- llama-cpp-python Installation ---")
try:
    import llama_cpp
    print(f"llama-cpp-python version: {getattr(llama_cpp, '__version__', 'unknown')}")
    print(f"llama_cpp file location: {llama_cpp.__file__}")
except Exception as e:
    print(f"llama_cpp import failed: {e}")

# 3. Attempt Llama(model_path=..., verbose=True)
print("\n--- Calling Llama(model_path=..., verbose=True) ---")
try:
    from llama_cpp import Llama
    print("Initiating Llama instance...")
    llm = Llama(model_path=model_path, n_ctx=512, verbose=True)
    print("\n[SUCCESS] Llama loaded model successfully!")
except Exception as e:
    import traceback
    print("\n[FULL EXCEPTION CAUGHT]:")
    traceback.print_exc()
    print(f"\nException repr: {e!r}")
