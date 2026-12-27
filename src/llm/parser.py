import json
import re
from typing import Optional, Dict, Any, List
from src.schema import CapabilityType, ActionItem, ParsedIntent


def parse_llm_json(raw_output: str) -> Optional[ParsedIntent]:
    """Parses and validates raw LLM output into typed ParsedIntent, supporting both
    canonical action/parameters and flat schema layouts."""
    if not raw_output or not raw_output.strip():
        return None

    # Strip reasoning tags if present
    clean = re.sub(r"<think>.*?</think>", "", raw_output, flags=re.S).strip()

    data: Optional[Dict[str, Any]] = None
    try:
        data = json.loads(clean)
    except json.JSONDecodeError:
        # Extract json block
        m = re.search(r"\{.*\}", clean, re.S)
        if m:
            try:
                data = json.loads(m.group())
            except Exception:
                return None
        else:
            return None

    if not isinstance(data, dict):
        return None

    intent_str = str(data.get("intent", "UNKNOWN")).upper().strip()
    try:
        intent_type = CapabilityType(intent_str)
    except ValueError:
        intent_type = CapabilityType.UNKNOWN

    raw_actions = data.get("actions", [])
    if not isinstance(raw_actions, list):
        raw_actions = []

    actions: List[ActionItem] = []
    for item in raw_actions:
        if not isinstance(item, dict):
            continue

        # Extract capability enum (support "action" or "type")
        act_str = str(item.get("action") or item.get("type") or "UNKNOWN").upper().strip()
        try:
            act_cap = CapabilityType(act_str)
        except ValueError:
            act_cap = CapabilityType.UNKNOWN

        # Extract parameters dictionary if present, merge with root item
        params: Dict[str, Any] = {}
        if isinstance(item.get("parameters"), dict):
            params.update(item["parameters"])

        def _get_val(key: str) -> str:
            val = params.get(key)
            if val is None:
                val = item.get(key)
            return str(val).strip() if val is not None else ""

        name = _get_val("name")
        target = _get_val("target")
        location = params.get("location") or item.get("location")
        drive = _get_val("drive")
        query = _get_val("query")
        url = _get_val("url")
        text = _get_val("text")
        keys = _get_val("keys")
        command = _get_val("command")
        
        amt_raw = params.get("amount") or item.get("amount") or 0
        try:
            amount = int(amt_raw)
        except (ValueError, TypeError):
            amount = 0

        action = ActionItem(
            capability=act_cap,
            name=name,
            target=target,
            location=str(location).strip() if location else None,
            drive=drive,
            query=query,
            url=url,
            text=text,
            keys=keys,
            command=command,
            amount=amount,
            params=params,
        )
        actions.append(action)

    question = str(data.get("question", "")).strip()

    return ParsedIntent(
        intent=intent_type,
        actions=actions,
        question=question,
        source="llm",
        confidence=0.9,
    )
