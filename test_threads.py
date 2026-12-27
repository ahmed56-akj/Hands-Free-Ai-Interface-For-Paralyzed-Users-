import os
import time
from llama_cpp import Llama

_project_dir = os.path.dirname(os.path.abspath(__file__))
model_path = os.path.join(_project_dir, "models", "Qwen3.5-0.8B-Q4_K_M.gguf")

cpu_count = os.cpu_count() or 4
threads = max(1, min(8, cpu_count - 1))
print(f"Testing with n_threads={threads}...")

t0 = time.time()
llm = Llama(model_path=model_path, n_ctx=512, n_threads=threads, verbose=False)
print(f"Loaded model in {time.time()-t0:.2f}s")

from src.llm.prompt import LLM_ACTION_SCHEMA, COMPACT_SYSTEM_PROMPT
t0 = time.time()
res = llm.create_chat_completion(
    messages=[
        {"role": "system", "content": COMPACT_SYSTEM_PROMPT},
        {"role": "user", "content": "open chrome"}
    ],
    max_tokens=48,
    temperature=0.0,
    response_format={"type": "json_object", "schema": LLM_ACTION_SCHEMA},
)
elapsed = time.time() - t0
print(f"Generated {len(res['choices'][0]['message']['content'])} chars in {elapsed:.2f}s:")
print(res['choices'][0]['message']['content'])
