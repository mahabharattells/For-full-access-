import json
import os
import re
import time
import urllib.error
import urllib.request

PREFERRED_MODELS = [
    "gemini-3-flash-preview",
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-flash-latest",
    "gemini-flash-lite-latest",
    "gemini-pro-latest",
    "gemini-2.5-flash",
    "gemini-2.0-flash",
]

_CACHED_MODELS = None
_WORKING_MODEL = None
_DEAD_MODELS = set()


def _safe_err_msg(err):
    body = ""
    if isinstance(err, urllib.error.HTTPError):
        try:
            body = err.read().decode("utf-8", errors="replace")[:600]
        except Exception:
            body = ""
    url_clean = re.sub(r"key=[^&\s]+", "key=***", str(getattr(err, "filename", "") or ""))
    return f"HTTP {getattr(err, 'code', '?')} ({url_clean}): {body or err}"


def discover_models(api_key):
    global _CACHED_MODELS
    if _CACHED_MODELS is not None:
        return _CACHED_MODELS

    env_model = os.environ.get("GEMINI_MODEL", "").strip()
    discovered = []
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for m in data.get("models", []):
            methods = m.get("supportedGenerationMethods", [])
            if "generateContent" not in methods:
                continue
            name = m.get("name", "").replace("models/", "")
            if "gemini" in name and "embedding" not in name and "tts" not in name and "image" not in name:
                discovered.append(name)
    except Exception as e:
        print(f"[GeminiClient] Model discovery fallback ({_safe_err_msg(e)})")

    ordered = []
    if env_model:
        ordered.append(env_model)
    for pref in PREFERRED_MODELS:
        if (not discovered or pref in discovered) and pref not in ordered:
            ordered.append(pref)
    for d in discovered:
        if "flash" in d and d not in ordered:
            ordered.append(d)
    for d in discovered:
        if d not in ordered:
            ordered.append(d)

    _CACHED_MODELS = ordered or list(PREFERRED_MODELS)
    print(f"[GeminiClient] Candidate models: {_CACHED_MODELS[:8]}")
    return _CACHED_MODELS


def generate_content(parts, api_key, json_mode=False, temperature=0.4, timeout=240, model=None, **_kwargs):
    global _WORKING_MODEL
    models = discover_models(api_key)
    cfg = {"temperature": temperature}
    if json_mode:
        cfg["responseMimeType"] = "application/json"
    payload = json.dumps({"contents": [{"parts": parts}], "generationConfig": cfg}).encode("utf-8")

    candidates = [m for m in models if m not in _DEAD_MODELS]
    if _WORKING_MODEL and _WORKING_MODEL in candidates:
        candidates.remove(_WORKING_MODEL)
        candidates.insert(0, _WORKING_MODEL)

    last_err = None
    for round_idx in range(2):
        if round_idx == 1:
            wait_s = 15
            print(f"[GeminiClient] All models hit transient errors; waiting {wait_s}s before retry round 2...")
            time.sleep(wait_s)

        for model in list(candidates):
            if model in _DEAD_MODELS:
                continue
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            req = urllib.request.Request(
                url,
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                _WORKING_MODEL = model
                return text
            except urllib.error.HTTPError as e:
                msg = _safe_err_msg(e)
                print(f"[GeminiClient] Model '{model}' failed: {msg}")
                last_err = RuntimeError(msg)
                if e.code in (404, 400):
                    _DEAD_MODELS.add(model)
                    continue
                if e.code in (429, 500, 502, 503, 504):
                    time.sleep(6)
                    continue
                raise last_err
            except Exception as e:
                last_err = e
                print(f"[GeminiClient] Model '{model}' error: {e}")
                time.sleep(3)
                continue

    raise RuntimeError(f"All Gemini models failed after 2 rounds. Last error: {last_err}")
