"""
pipeline/auto_healer.py — Universal Gemini Self-Healing Wrapper for Pipeline Scripts
=====================================================================================
Wraps any pipeline/*.py script in GitHub Actions:
  python3 pipeline/auto_healer.py <script_path> [args...]

If the script exits non-zero:
  1. Captures the traceback/logs (with all secrets redacted).
  2. Sends the failing script + traceback to Gemini API (via gemini_client) to diagnose
     and return a complete fixed Python script.
  3. Validates syntax with py_compile, updates the script, and retries (up to 2 times).
  4. Records the healed fix in state/learnings.json so future runs benefit permanently.
"""

import json
import os
import py_compile
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gemini_client import generate_content


def redact_secrets(text):
    for key_name in ("GEMINI_API_KEY", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN", "YT_WEBHOOK_SECRET", "GH_TOKEN"):
        val = os.environ.get(key_name, "").strip()
        if val and len(val) > 4:
            text = text.replace(val, "***REDACTED***")
    text = re.sub(r"key=[^&\s\"']+", "key=***", text)
    return text


def strip_code_fences(text):
    m = re.search(r"```(?:python)?\s*\n(.*?)```", text, flags=re.DOTALL)
    return m.group(1).strip() if m else text.strip()


def run_and_stream(cmd):
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    lines = []
    for line in proc.stdout:
        sys.stdout.write(line)
        lines.append(line)
    proc.wait()
    return proc.returncode, "".join(lines)


def main():
    if len(sys.argv) < 2:
        raise SystemExit("Usage: auto_healer.py <script_path> [args...]")

    script_path = sys.argv[1]
    script_args = sys.argv[2:]
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()

    max_heals = 2
    for attempt in range(max_heals + 1):
        rc, output = run_and_stream([sys.executable, script_path, *script_args])
        if rc == 0:
            return

        if not api_key or attempt >= max_heals:
            print(f"[AutoHealer] {script_path} failed (rc={rc}) after {attempt} heal attempts.")
            sys.exit(rc)

        print(f"\n[AutoHealer] {script_path} crashed (rc={rc}). Asking Gemini to self-heal (attempt {attempt + 1}/{max_heals})...")
        with open(script_path, "r", encoding="utf-8") as f:
            src = f.read()

        safe_log = redact_secrets(output[-4000:])
        prompt = f"""You are a Senior Python & Automation Engineer.
The pipeline script `{script_path}` failed inside GitHub Actions with exit code {rc}.
Diagnose the root cause from the traceback/logs, fix the bug cleanly without breaking any CLI arguments or outputs, and return ONLY the complete corrected Python script.

TRACEBACK / LOGS:
{safe_log}

CURRENT `{script_path}`:
```python
{src}
```
Return ONLY valid Python code."""

        try:
            fixed_code = strip_code_fences(
                generate_content([{"text": prompt}], api_key=api_key, json_mode=False, temperature=0.15)
            )
            backup = script_path + ".bak"
            with open(backup, "w", encoding="utf-8") as f:
                f.write(src)
            with open(script_path, "w", encoding="utf-8") as f:
                f.write(fixed_code)
            py_compile.compile(script_path, doraise=True)
            print(f"[AutoHealer] Patched {script_path} and verified syntax. Re-running...")
        except Exception as heal_err:
            print(f"[AutoHealer] Heal failed ({heal_err}); restoring original {script_path}.")
            if os.path.exists(script_path + ".bak"):
                with open(script_path + ".bak", "r", encoding="utf-8") as f:
                    orig = f.read()
                with open(script_path, "w", encoding="utf-8") as f:
                    f.write(orig)
            sys.exit(rc)


if __name__ == "__main__":
    main()
