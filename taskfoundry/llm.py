"""Small, dependency-free model client with recording and replay.

The factory only needs one operation: send a prompt and receive a JSON object.
Every live response is recorded with a hash of the prompt that produced it, so a
run can be replayed later without model access and regenerate identical packages.
"""

import hashlib
import json
import os
import random
import re
import threading
import time
import urllib.error
import urllib.request

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
OPENAI_COMPATIBLE = {
    "groq": ("https://api.groq.com/openai/v1/chat/completions", "GROQ_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1/chat/completions", "OPENROUTER_API_KEY"),
}
RETRYABLE = {408, 429, 500, 502, 503, 504}


class ModelError(RuntimeError):
    pass


class QuotaExhausted(RuntimeError):
    """The provider's daily request quota is used up. Retrying cannot help until it resets.

    Deliberately not a ModelError: a candidate must not be rejected for it. The factory stops
    cleanly instead and keeps every task it has already accepted.
    """


def retry_after(body):
    """Seconds the provider asks us to wait (Gemini's "retryDelay"), or 0 when it does not say."""
    match = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', body)
    return float(match.group(1)) if match else 0.0


def prompt_hash(system, prompt):
    return hashlib.sha256(f"{system}\n\x00\n{prompt}".encode()).hexdigest()


def parse_json(text):
    """Accept a bare JSON object, optionally wrapped in a Markdown fence."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text
        text = text.rsplit("```", 1)[0]
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ModelError("The model did not return a JSON object.")
    try:
        value = json.loads(text[start:end + 1])
    except json.JSONDecodeError as error:
        raise ModelError(f"The model returned malformed JSON: {error.msg} at {error.pos}.") from error
    if not isinstance(value, dict):
        raise ModelError("The model did not return a JSON object.")
    return value


class Client:
    """Live client for Gemini (native REST) or OpenAI-compatible providers."""

    def __init__(self, model, keys=None, min_interval=1.0, retries=8, timeout=240):
        if "/" not in model:
            raise ValueError("Name the model with its provider, for example gemini/gemini-3.5-flash-lite.")
        self.model = model
        self.provider, self.name = model.split("/", 1)
        self.keys = dict(keys or {})
        self.min_interval = min_interval
        self.retries = retries
        self.timeout = timeout
        self.lock = threading.Lock()
        self.last_call = 0.0
        self.usage = {"calls": 0, "input_tokens": 0, "output_tokens": 0}
        if self.provider != "gemini" and self.provider not in OPENAI_COMPATIBLE:
            raise ValueError(f"Unsupported model provider: {self.provider}")
        if not self._key():
            raise ValueError(f"No API key found for {self.provider}. Add it to the env file.")

    def _key(self):
        name = "GEMINI_API_KEY" if self.provider == "gemini" else OPENAI_COMPATIBLE[self.provider][1]
        return self.keys.get(name) or os.environ.get(name)

    def _request(self, system, prompt, temperature, max_tokens):
        if self.provider == "gemini":
            body = {
                "systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": temperature, "maxOutputTokens": max_tokens,
                    "responseMimeType": "application/json",
                },
            }
            url = GEMINI_URL.format(model=self.name)
            headers = {"Content-Type": "application/json", "x-goog-api-key": self._key()}
        else:
            url = OPENAI_COMPATIBLE[self.provider][0]
            body = {
                "model": self.name, "temperature": temperature, "max_tokens": max_tokens,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            }
            headers = {"Content-Type": "application/json", "Authorization": f"Bearer {self._key()}"}
        request = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            payload = json.load(response)
        if self.provider == "gemini":
            candidates = payload.get("candidates") or []
            if not candidates or "content" not in candidates[0]:
                reason = candidates[0].get("finishReason") if candidates else "no candidates"
                raise ModelError(f"The model returned no content ({reason}).")
            text = "".join(part.get("text", "") for part in candidates[0]["content"].get("parts", []))
            meta = payload.get("usageMetadata", {})
            usage = (meta.get("promptTokenCount", 0), meta.get("candidatesTokenCount", 0))
        else:
            text = payload["choices"][0]["message"]["content"]
            meta = payload.get("usage", {})
            usage = (meta.get("prompt_tokens", 0), meta.get("completion_tokens", 0))
        return text, usage

    def complete(self, system, prompt, temperature=0.2, max_tokens=24000):
        delay = 4.0
        for attempt in range(self.retries + 1):
            with self.lock:
                wait = self.min_interval - (time.monotonic() - self.last_call)
                if wait > 0:
                    time.sleep(wait)
                self.last_call = time.monotonic()
            started = time.monotonic()
            try:
                text, (tokens_in, tokens_out) = self._request(system, prompt, temperature, max_tokens)
            except urllib.error.HTTPError as error:
                body = error.read().decode(errors="replace") if error.code == 429 else ""
                wait = retry_after(body)
                # Only a daily quota with a reset hours away is final; short waits are ordinary rate limits.
                if "PerDay" in body and wait >= 3600:
                    raise QuotaExhausted(f"{self.model} has used its daily request quota.") from None
                if error.code in RETRYABLE and attempt < self.retries:
                    time.sleep(min(max(delay, wait), 120) + random.uniform(0, 2))
                    delay = min(delay * 2, 90)
                    continue
                raise ModelError(f"{self.model} returned HTTP {error.code}.") from None
            except (urllib.error.URLError, TimeoutError, ModelError) as error:
                if attempt < self.retries:
                    time.sleep(delay)
                    delay = min(delay * 2, 90)
                    continue
                raise ModelError(f"{self.model} request failed: {type(error).__name__}.") from None
            with self.lock:
                self.usage["calls"] += 1
                self.usage["input_tokens"] += tokens_in
                self.usage["output_tokens"] += tokens_out
            return {
                "model": self.model, "prompt_sha256": prompt_hash(system, prompt), "text": text,
                "input_tokens": tokens_in, "output_tokens": tokens_out,
                "seconds": round(time.monotonic() - started, 2),
            }
        raise ModelError(f"{self.model} did not answer after {self.retries + 1} attempts.")


class ReplayClient:
    """Serve recorded responses by prompt hash, so a run rebuilds without model access.

    If a prompt's hash is not recorded (some machine-specific text reached it), the response recorded
    for the same candidate and step is served instead and counted as drift. The replay command then
    still compares every task archive byte for byte, so drift can never pass silently.
    """

    def __init__(self, records):
        self.model = "replay"
        self.responses = {}
        self.slots = {}
        for record in records:
            self.responses.setdefault(record["prompt_sha256"], []).append(record)
            if record.get("candidate") and record.get("step"):
                self.slots.setdefault((record["candidate"], record["step"]), []).append(record)
        self.usage = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "drift": 0}
        self.lock = threading.Lock()

    @staticmethod
    def _next(queue):
        for record in queue or []:
            if not record.get("_served"):
                record["_served"] = True
                return record
        return None

    def complete(self, system, prompt, temperature=0.2, max_tokens=24000, slot=None):
        with self.lock:
            record = self._next(self.responses.get(prompt_hash(system, prompt)))
            if record is None and slot:
                record = self._next(self.slots.get(tuple(slot)))
                if record is not None:
                    self.usage["drift"] += 1
            if record is None:
                raise ModelError("Replay has no recorded response for this prompt.")
            if "error" in record:
                raise ModelError(record["error"])  # The recorded run's call failed here; fail the same way.
            self.usage["calls"] += 1
            return record
