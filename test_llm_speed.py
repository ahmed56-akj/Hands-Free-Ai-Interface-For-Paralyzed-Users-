import os
import sys
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

_project_dir = os.path.dirname(os.path.abspath(__file__))
model_path = os.path.join(_project_dir, "models", "Qwen3.5-0.8B-Q4_K_M.gguf")

from llama_cpp import Llama

llm = Llama(model_path=model_path, n_ctx=1024, verbose=False)

# Test 1: plain completion without grammar/schema
print("Test 1: Simple prompt without grammar...")
t0 = time.time()
res1 = llm.create_chat_completion(
    messages=[{"role": "user", "content": "Say hello in one word"}],
    max_tokens=10,
    temperature=0.0,
)
print(f"Test 1 completed in {time.time()-t0:.2f}s:")
print(res1["choices"][0]["message"]["content"])

# Test 2: json schema test
from src.llm.prompt import LLM_ACTION_SCHEMA, COMPACT_SYSTEM_PROMPT
print("\nTest 2: With JSON schema...")
t0 = time.time()
res2 = llm.create_chat_completion(
    messages=[
        {"role": "system", "content": COMPACT_SYSTEM_PROMPT},
        {"role": "user", "content": "open chrome"}
    ],
    max_tokens=64,
    temperature=0.0,
    response_format={"type": "json_object", "schema": LLM_ACTION_SCHEMA},
)
print(f"Test 2 completed in {time.time()-t0:.2f}s:")
print(res2["choices"][0]["message"]["content"])
