import subprocess
import re
from typing import Tuple
from src.safety import DANGEROUS_SHELL_PATTERNS

SAFE_COMMAND_PREFIXES = [
    "ipconfig", "dir", "echo", "python --version", "python -V", "node --version",
    "node -v", "git --version", "hostname", "whoami", "systeminfo", "ping",
    "Get-ChildItem", "Get-Process", "Get-Service"
]


def is_safe_command(cmd: str) -> bool:
    clean = cmd.strip()
    return any(clean.lower().startswith(p.lower()) for p in SAFE_COMMAND_PREFIXES)


def run_shell_command(command: str, use_powershell: bool = True) -> Tuple[bool, str]:
    """Safely executes practical Windows shell commands with safety filtering."""
    cmd = command.strip()
    if not cmd:
        return False, "Empty shell command"

    for pat in DANGEROUS_SHELL_PATTERNS:
        if re.search(pat, cmd, re.I):
            return False, f"Refused potentially destructive shell command: '{cmd}'"

    shell_exe = ["powershell", "-NoProfile", "-Command", cmd] if use_powershell else ["cmd", "/c", cmd]
    try:
        res = subprocess.run(shell_exe, capture_output=True, text=True, timeout=15)
        output = (res.stdout or res.stderr or "").strip()
        lines = output.splitlines()
        preview = lines[0] if lines else "Executed (no output)"
        if len(lines) > 1:
            preview += f" ... ({len(lines)} lines)"
        return res.returncode == 0, f"Shell Result: {preview}"
    except subprocess.TimeoutExpired:
        return False, f"Command timed out: {cmd}"
    except Exception as e:
        return False, f"Command execution error: {e}"


def run_safe_command(command: str) -> Tuple[bool, str]:
    """Runs a verified read-only or diagnostic shell command."""
    if not is_safe_command(command):
        return False, f"Command '{command}' is not in the safe diagnostic command list"
    return run_shell_command(command)
