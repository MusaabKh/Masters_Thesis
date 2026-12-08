import requests
import time
from dataclasses import dataclass, field


@dataclass(frozen=True)
class LLMResponse:
    text: str
    model: str
    backend: str
    prompt_chars: int
    completion_chars: int
    latency_s: float
    extra: dict = field(default_factory=dict)  # token counts and so on, not the same for every backend


class OpenAICompatibleBackend:
    name = "openai-compatible"

    def __init__(self, model, base_url="http://127.0.0.1:1234/v1", api_key="not-needed", timeout_s=600.0):
        self.model = model
        base_url = base_url.rstrip("/")
        if not base_url.endswith("/v1"):
            base_url += "/v1"
        self.base_url = base_url
        self.api_key = api_key
        self.timeout_s = timeout_s

    def _headers(self):
        return {"Authorization": "Bearer %s" % self.api_key}

    def is_ready(self):
        try:
            r = requests.get("%s/models" % self.base_url, headers=self._headers(), timeout=5)
            r.raise_for_status()
        except Exception as e:
            return False, ("OpenAI-compatible server not reachable at %s (%s). "
                           "Is LM Studio / vLLM / your runner started?" % (self.base_url, e))
        models = set(m.get("id", "") for m in r.json().get("data", []))
        msg = "Server ready; model %s present." % self.model
        if self.model in models:
            return True, msg
        # the server may list it without the org/ part or the :tag
        base = self.model.split("/")[-1].split(":")[0]
        if any(base in m for m in models):
            return True, msg
        return False, "Model %r not loaded. Server reports: %s" % (self.model, sorted(models))

    def generate(self, prompt, *, system=None, max_tokens=400, temperature=0.3):
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        body = {"model": self.model, "messages": messages, "temperature": float(temperature),
                "max_tokens": int(max_tokens), "stream": False}
        t0 = time.perf_counter()
        r = requests.post("%s/chat/completions" % self.base_url, json=body, headers=self._headers(),
                          timeout=self.timeout_s)
        r.raise_for_status()
        latency = time.perf_counter() - t0

        j = r.json()
        choice = j.get("choices", [{}])[0]
        message = choice.get("message") or {}
        text = (message.get("content") or "").strip()
        usage = j.get("usage") or {}
        details = usage.get("completion_tokens_details") or {}
        extra = dict(prompt_tokens=usage.get("prompt_tokens"), completion_tokens=usage.get("completion_tokens"),
                     reasoning_tokens=details.get("reasoning_tokens"), total_tokens=usage.get("total_tokens"),
                     finish_reason=choice.get("finish_reason"), id=j.get("id"))
        # reasoning models (qwq, deepseek-r1) put the thinking here
        extra["reasoning_content"] = (message.get("reasoning_content") or "").strip()
        nchars = sum(len(m["content"]) for m in messages)
        return LLMResponse(text, self.model, self.name, nchars, len(text), latency, extra)


class OllamaBackend:
    name = "ollama"

    def __init__(self, model='qwen2.5:3b', base_url="http://localhost:11434", timeout_s=600.):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout_s = timeout_s

    def is_ready(self):
        try:
            r = requests.get(self.base_url + "/api/tags", timeout=5)
            r.raise_for_status()
        except Exception as e:
            return False, ("Ollama not reachable at %s (%s). Start it with `ollama serve` "
                           "or launch the Ollama app." % (self.base_url, e))
        models = {m["name"] for m in r.json().get("models", [])}
        base = self.model.split(":")[0]  # match without the tag (:latest, :3b...)
        if self.model in models or any(base in m for m in models):
            return True, "Ollama ready; model %s present." % self.model
        return False, ("Model %r not pulled. Run: `ollama pull %s` (small ~2 GB download for 3B)."
                       % (self.model, self.model))

    def generate(self, prompt, *, system=None, max_tokens=400, temperature=0.3):
        body = {"model": self.model, "prompt": prompt, "stream": False,
                "options": {"temperature": float(temperature), "num_predict": int(max_tokens)}}
        if system:
            body["system"] = system
        t0 = time.perf_counter()
        r = requests.post(self.base_url + "/api/generate", json=body, timeout=self.timeout_s)
        r.raise_for_status()
        latency = time.perf_counter() - t0

        j = r.json()
        text = (j.get("response") or "").strip()
        keep = ("created_at", "eval_count", "eval_duration", "prompt_eval_count",
                "prompt_eval_duration", "total_duration", "done_reason")
        extra = {k: j[k] for k in keep if k in j}
        return LLMResponse(text=text, model=self.model, backend=self.name, prompt_chars=len(prompt),
                           completion_chars=len(text), latency_s=latency, extra=extra)
