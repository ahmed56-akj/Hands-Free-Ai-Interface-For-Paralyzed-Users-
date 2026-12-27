import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

_project_dir = os.path.dirname(os.path.abspath(__file__))
if _project_dir not in sys.path:
    sys.path.insert(0, _project_dir)

from src.llm.llama_client import LlamaClient
from src.llm.parser import parse_llm_json

print("==================================================")
print(" Testing Qwen3.5-0.8B Inference                   ")
print("==================================================")

client = LlamaClient()
print(f"Active model: {client.active_model_name}")
print(f"Is ready: {client.is_ready()}")

if not client.is_ready():
    print("FAILED: LlamaClient is not ready.")
    sys.exit(1)

test_prompt = "open chrome"
print(f"\nTesting prompt: {test_prompt!r}...")
raw_json = client.generate_json(test_prompt, timeout_sec=15.0)
print(f"Raw output: {raw_json}")

if raw_json:
    parsed = parse_llm_json(raw_json)
    print(f"Parsed intent: {parsed.intent if parsed else None}")
    if parsed and parsed.actions:
        for idx, act in enumerate(parsed.actions):
            print(f"  Action #{idx}: capability={act.capability.value}, target={act.target}, name={act.name}")
    print("[SUCCESS] Qwen3.5 inference is fully working!")
    sys.exit(0)
else:
    print("[FAIL] Inference returned empty or timed out.")
    sys.exit(1)
