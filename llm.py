import random
import sys
import time
from dataclasses import dataclass
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
import numpy as np
import importlib

# The SDK sends requests with httpx or its fork httpx2 (whichever is installed). Catch timeouts from either.
NET_ERRORS = ()
for _name in ("httpx", "httpx2"):
    try:
        _mod = importlib.import_module(_name)
        NET_ERRORS += (_mod.TimeoutException, _mod.NetworkError)
    except ImportError:
        pass

# Reads .env and puts the API key into the program's environment
load_dotenv()

BOT_MODEL = "gemini-3.5-flash-lite"
JUDGE_MODEL = "gemini-3.8-flash"
EMBED_MODEL = "gemini-embedding-2"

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

def embed(texts: list[str], task_type: str) -> np.ndarray:
    """Embed a list of texts -> array of shape (len(texts), dim)."""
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


