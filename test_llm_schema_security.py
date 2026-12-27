import os
import sys

_project_dir = os.path.dirname(os.path.abspath(__file__))
if _project_dir not in sys.path:
    sys.path.insert(0, _project_dir)

from src.llm.prompt import ALLOWED_LLM_CAPABILITIES, LLM_ACTION_SCHEMA, get_system_prompt

print("==================================================")
print(" LLM Schema Security Verification                 ")
print("==================================================")

results = []

def check(name: str, condition: bool):
    results.append(condition)
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}")

# 1. RUN_COMMAND and RUN_SAFE_COMMAND must NOT be in allowed capabilities
check("RUN_COMMAND not in ALLOWED_LLM_CAPABILITIES", "RUN_COMMAND" not in ALLOWED_LLM_CAPABILITIES)
check("RUN_SAFE_COMMAND not in ALLOWED_LLM_CAPABILITIES", "RUN_SAFE_COMMAND" not in ALLOWED_LLM_CAPABILITIES)

# 2. Check intent enum
intent_enum = LLM_ACTION_SCHEMA["properties"]["intent"]["enum"]
check("RUN_COMMAND not in intent enum", "RUN_COMMAND" not in intent_enum)
check("RUN_SAFE_COMMAND not in intent enum", "RUN_SAFE_COMMAND" not in intent_enum)

# 3. Check actions item action enum
action_enum = LLM_ACTION_SCHEMA["properties"]["actions"]["items"]["properties"]["action"]["enum"]
check("RUN_COMMAND not in action enum", "RUN_COMMAND" not in action_enum)
check("RUN_SAFE_COMMAND not in action enum", "RUN_SAFE_COMMAND" not in action_enum)

# 4. Check actions item type enum
type_enum = LLM_ACTION_SCHEMA["properties"]["actions"]["items"]["properties"]["type"]["enum"]
check("RUN_COMMAND not in type enum", "RUN_COMMAND" not in type_enum)
check("RUN_SAFE_COMMAND not in type enum", "RUN_SAFE_COMMAND" not in type_enum)

# 5. Check 'command' parameter removed from parameters properties
param_props = LLM_ACTION_SCHEMA["properties"]["actions"]["items"]["properties"]["parameters"]["properties"]
check("'command' parameter not exposed in schema", "command" not in param_props)

# 6. Verify single source of truth: schema enum is identical to ALLOWED_LLM_CAPABILITIES
check("Schema intent enum is ALLOWED_LLM_CAPABILITIES", intent_enum == ALLOWED_LLM_CAPABILITIES)
check("Schema action enum is ALLOWED_LLM_CAPABILITIES", action_enum == ALLOWED_LLM_CAPABILITIES)

# 7. Check system prompt contains the allowed capabilities and does not contain RUN_COMMAND
prompt = get_system_prompt()
check("System prompt does not contain RUN_COMMAND", "RUN_COMMAND" not in prompt)
check("System prompt specifies English only", "Input is English only" in prompt)

print("--------------------------------------------------")
passed = sum(results)
total = len(results)
print(f"Results: {passed}/{total} tests passed ({(passed/total)*100:.0f}%)")

if passed == total:
    print("ALL LLM SCHEMA SECURITY TESTS PASSED SUCCESSFULLY!")
    sys.exit(0)
else:
    print(f"FAILURES: {total - passed} test(s) failed.")
    sys.exit(1)
