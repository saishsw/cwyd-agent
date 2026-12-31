import json
import os
import random
import re
import sys
import time
from dataclasses import dataclass
from types import SimpleNamespace
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
import numpy as np
import importlib
import requests

NET_ERRORS = ()
for _name in ("httpx", "httpx2"):
    try:
        _mod = importlib.import_module(_name)
        NET_ERRORS += (_mod.TimeoutException, _mod.NetworkError)
    except ImportError:
        pass

# Reads .env and puts the API key into the program's environment
load_dotenv()

DEFAULT_BOT_MODEL = "gemini-3.5-flash-lite"
BOT_MODEL = os.getenv("CWYD_BOT_MODEL", DEFAULT_BOT_MODEL)
MODEL_TAG = "" if BOT_MODEL == DEFAULT_BOT_MODEL else f"@{BOT_MODEL}"
JUDGE_MODEL = os.getenv("CWYD_JUDGE_MODEL", "gemini-3.8-flash")
EMBED_MODEL = os.getenv("CWYD_EMBED_MODEL", "gemini-embedding-2")

MAX_RETRIES = 5                   
RETRYABLE = {408, 429, 500, 502, 503, 504}     # HTTP Exceptions that warrant a retry
MAX_SERVER_WAIT_S = 90   # server asks for longer than this = probably a daily quota

# Creating an object that talks to Google - grabs API Key in the env 
client = genai.Client(http_options=types.HttpOptions(timeout=60_000))

# A python decorator that creates the boilerplate methods for data-storing classes
@dataclass
class LLMResult:
    text: str
    input_tokens: int
    output_tokens: int
    latency_s: float
    raw: object

def server_retry_delay(e) -> float | None:
    try:
        for d in e.details["error"]["details"]:             
            if d.get("@type", "").endswith("RetryInfo"):    
                return float(d["retryDelay"].rstrip("s"))    # time as a double
    except (KeyError, TypeError, AttributeError, ValueError):
        pass                                                 
    return None

def _with_retry(call):
    """Run call() with backoff on transient errors. Returns (result, latency_s)."""
    for attempt in range(MAX_RETRIES):
        try:
            start = time.perf_counter()
            result = call()                               # the actual API request
            return result, time.perf_counter() - start    # returns the resp, latency
        except errors.APIError as e:
            if e.code not in RETRYABLE or attempt == MAX_RETRIES - 1:
                raise
            server_wait = server_retry_delay(e)
            if server_wait and server_wait > MAX_SERVER_WAIT_S:
                raise
            wait = max(2 ** attempt, server_wait or 0) + random.random()
            print(f"[llm] {e.code} error, retry {attempt + 1}/{MAX_RETRIES - 1} in {wait:.1f}s", file=sys.stderr)
            time.sleep(wait)
        except NET_ERRORS as e:    
            if attempt == MAX_RETRIES - 1:
                raise
            wait = 2 ** attempt + random.random()
            print(f"[llm] {type(e).__name__}, retry {attempt + 1}/{MAX_RETRIES - 1} in {wait:.1f}s", file=sys.stderr)
            time.sleep(wait)

def generate(contents, model=BOT_MODEL, system=None, tools=None, thinking="low", schema=None):
    if not model.startswith("gemini"):                       # local model: same inputs, same LLMResult back
        return _ollama_generate(contents, model, system, tools, schema)
    config = types.GenerateContentConfig(
        system_instruction=system,      # Sets the system prompt
        tools=tools,        # Passes a list of callable tools the model is allowed to use
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),   # Disabling gives us more control over calls.
        thinking_config=types.ThinkingConfig(thinking_level=thinking),
        response_mime_type="application/json" if schema else None,   # force JSON output only when a schema is given
        response_schema=schema,   
    )

    resp, latency = _with_retry(lambda: client.models.generate_content(model=model, contents=contents, config=config))

    usage = resp.usage_metadata

    return LLMResult(
        text=resp.text or "",  # None when the model requests a tool, so normalize to "" when resp.text is None
        input_tokens=usage.prompt_token_count or 0,  # `or 0` guards against None
        output_tokens=(usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0),  # visible + thinking tokens
        latency_s=latency,
        raw=resp,
    )

# ---------------- local models (Ollama) ----------------
# The rest of the project speaks Gemini's message format. This adapter translates that format to Ollama's
# and the reply back, so bots.py and evals.py work unchanged with a local model.
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "16384"))   # Ollama's default window is small: long agent chats get cut silently
OLLAMA_THINK = os.getenv("OLLAMA_THINK")                      # unset = model default; "0" = thinking off (faster)


def _to_ollama_messages(contents, system) -> list[dict]:
    """Gemini-style contents (a string, or a history of Content objects / dicts) -> Ollama chat messages."""
    messages = [{"role": "system", "content": system}] if system else []
    if isinstance(contents, str):
        return messages + [{"role": "user", "content": contents}]
    for c in contents:
        role = c["role"] if isinstance(c, dict) else c.role
        parts = c["parts"] if isinstance(c, dict) else (c.parts or [])
        text, calls = "", []
        for p in parts:
            p = types.Part(**p) if isinstance(p, dict) else p
            if p.text:
                text += p.text
            if p.function_call:
                calls.append({"function": {"name": p.function_call.name, "arguments": dict(p.function_call.args or {})}})
            if p.function_response:                           # a tool result goes back as a "tool" message
                messages.append({"role": "tool", "tool_name": p.function_response.name,
                                 "content": json.dumps(p.function_response.response, default=str)})
        if text or calls:
            msg = {"role": "assistant" if role == "model" else "user", "content": text}
            if calls:
                msg["tool_calls"] = calls
            messages.append(msg)
    return messages


def _ollama_generate(contents, model, system, tools, schema) -> LLMResult:
    body = {"model": model, "messages": _to_ollama_messages(contents, system), "stream": False,
            "options": {"num_ctx": OLLAMA_NUM_CTX, "temperature": 0}}
    if tools:                                                 # Gemini FunctionDeclarations -> Ollama tool specs
        body["tools"] = [{"type": "function", "function": {
            "name": d.name, "description": d.description,
            "parameters": d.parameters_json_schema or {"type": "object", "properties": {}}}}
            for t in tools for d in t.function_declarations]
    if schema:
        body["format"] = schema.model_json_schema()           # constrain the reply to the schema's JSON shape
    if OLLAMA_THINK is not None:
        body["think"] = OLLAMA_THINK == "1"
    try:
        start = time.perf_counter()
        r = requests.post(f"{OLLAMA_URL}/api/chat", json=body, timeout=600)
        latency = time.perf_counter() - start
    except requests.ConnectionError as e:
        raise RuntimeError(f"Can't reach Ollama at {OLLAMA_URL}. Is the Ollama app running?") from e
    if r.status_code >= 400:                                  # e.g. 404 = model not pulled: run `ollama pull <model>`
        raise RuntimeError(f"Ollama {r.status_code}: {r.text[:300]}")
    data = r.json()
    msg = data.get("message") or {}

    text = re.sub(r"<think>.*?</think>", "", msg.get("content") or "", flags=re.DOTALL).strip()
    parts = [types.Part(text=text)] if text else []
    for i, tc in enumerate(msg.get("tool_calls") or []):      # Ollama tool calls -> Gemini function_call parts
        fn = tc.get("function") or {}
        args = fn.get("arguments") or {}
        if isinstance(args, str):                             # some models send arguments as a JSON string
            try:
                args = json.loads(args)
            except json.JSONDecodeError:
                args = {}
        parts.append(types.Part(function_call=types.FunctionCall(id=tc.get("id") or f"call_{i}",
                                                                 name=fn.get("name", ""), args=args)))
    raw = SimpleNamespace(candidates=[SimpleNamespace(content=types.Content(role="model", parts=parts))],
                          parsed=schema.model_validate_json(text) if schema else None)
    return LLMResult(text=text, input_tokens=data.get("prompt_eval_count") or 0,
                     output_tokens=data.get("eval_count") or 0, latency_s=latency, raw=raw)


def embed(texts: list[str], task_type: str) -> np.ndarray:
    """Embed a list of texts -> array of shape (len(texts), dim)."""
    if not EMBED_MODEL.startswith("gemini"):                                 # local embedding model via Ollama
        r = requests.post(f"{OLLAMA_URL}/api/embed", json={"model": EMBED_MODEL, "input": texts}, timeout=600)
        if r.status_code >= 400:
            raise RuntimeError(f"Ollama {r.status_code}: {r.text[:300]}")
        vectors = r.json().get("embeddings") or []
        if len(vectors) != len(texts):
            raise ValueError(f"Sent {len(texts)} texts, got {len(vectors)} embeddings")
        return np.array(vectors, dtype=np.float32)
    contents = [types.Content(parts=[types.Part(text=t)]) for t in texts]   # one Content per text, or embedding-2 merges them
    config = types.EmbedContentConfig(task_type=task_type)
    resp, _ = _with_retry(lambda: client.models.embed_content(model=EMBED_MODEL, contents=contents, config=config))
    if len(resp.embeddings) != len(texts):                                  # fail loudly, never silently
        raise ValueError(f"Sent {len(texts)} texts, got {len(resp.embeddings)} embeddings")
    return np.array([e.values for e in resp.embeddings], dtype=np.float32)

if __name__ == "__main__":
    # Smoke test: does a basic call work, and are measurements filled in?
    r = generate("Say hi in five words.")
    print(f"{r.text!r} | in={r.input_tokens} out={r.output_tokens} | {r.latency_s:.2f}s")

    # Statelessness demo: two separate calls share no memory
    generate("My name is Saish.")
    print("Separate call:", generate("What's my name?").text)

    # Same question, but we resend the history ourselves
    history = [
        {"role": "user", "parts": [{"text": "My name is Saish."}]},
        {"role": "model", "parts": [{"text": "Nice to meet you, Saish."}]},
        {"role": "user", "parts": [{"text": "What's my name?"}]},
    ]
    print("With history:", generate(history).text)


