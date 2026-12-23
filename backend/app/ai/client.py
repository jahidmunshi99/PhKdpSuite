"""Thin, provider-agnostic wrapper for calling an LLM to generate text.

Supports three providers: OpenAI, Anthropic (Claude), and a local Ollama server. This is the
only place in the project that talks to an external AI provider -- used by Title Builder and
Listing Builder's "ai_assisted" copy mode (app.titles.pipeline / app.listings.pipeline), via the
AI settings stored in app.ai.settings_store.

Design notes:
  - A provider failure (missing key, network error, bad response, rate limit) always raises
    AIError with a message that's safe to show directly in the UI -- callers don't need to
    catch anything more specific.
  - Nothing here ever logs or stores the API key; it's passed through from the caller (which
    reads it from the database) straight into the request headers.
  - There is no retry/backoff here deliberately: these are small, synchronous, user-initiated
    calls (one Title Builder or Listing Builder run), not the high-volume Amazon scraping this
    project is otherwise careful about pacing.
"""
import httpx

PROVIDERS = {"openai", "anthropic", "ollama"}

DEFAULT_MODELS = {
    "openai": "gpt-4o-mini",
    "anthropic": "claude-3-5-haiku-20241022",
    "ollama": "llama3.1",
}


class AIError(Exception):
    """Raised for any AI-provider failure: not configured, unreachable, or a bad response."""


def generate_text(
    system: str,
    prompt: str,
    *,
    provider: str,
    api_key: str | None = None,
    model: str | None = None,
    ollama_base_url: str | None = None,
    timeout: float = 45.0,
) -> str:
    if provider not in PROVIDERS:
        raise AIError(f"Unknown AI provider '{provider}'. Must be one of {sorted(PROVIDERS)}.")
    if provider == "openai":
        return _openai(system, prompt, api_key, model, timeout)
    if provider == "anthropic":
        return _anthropic(system, prompt, api_key, model, timeout)
    return _ollama(system, prompt, model, ollama_base_url, timeout)


def test_connection(
    *, provider: str, api_key: str | None = None, model: str | None = None,
    ollama_base_url: str | None = None, timeout: float = 20.0,
) -> str:
    """Sends a tiny prompt and returns the reply text, or raises AIError. Used by the
    Settings screen's "Test connection" button."""
    return generate_text(
        "You are a connectivity test. Reply with exactly one word.",
        "Reply with the single word: ok",
        provider=provider, api_key=api_key, model=model, ollama_base_url=ollama_base_url, timeout=timeout,
    )


def _extract_error(resp: httpx.Response) -> str:
    try:
        data = resp.json()
        if isinstance(data, dict):
            err = data.get("error")
            if isinstance(err, dict):
                return str(err.get("message") or err)[:300]
            if err:
                return str(err)[:300]
        return str(data)[:300]
    except Exception:
        return (resp.text or "")[:300]


def _openai(system: str, prompt: str, api_key: str | None, model: str | None, timeout: float) -> str:
    if not api_key:
        raise AIError("No OpenAI API key is set. Add one in Settings → AI integration.")
    try:
        resp = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model or DEFAULT_MODELS["openai"],
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "temperature": 0.7,
            },
            timeout=timeout,
        )
    except httpx.HTTPError as exc:
        raise AIError(f"Could not reach OpenAI: {exc}") from exc
    if resp.status_code == 401:
        raise AIError("OpenAI rejected the API key (401). Check the key in Settings.")
    if resp.status_code == 429:
        raise AIError("OpenAI rate-limited this request (429). Try again shortly.")
    if resp.status_code != 200:
        raise AIError(f"OpenAI returned an error ({resp.status_code}): {_extract_error(resp)}")
    data = resp.json()
    try:
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise AIError("OpenAI returned an unexpected response shape.") from exc


def _anthropic(system: str, prompt: str, api_key: str | None, model: str | None, timeout: float) -> str:
    if not api_key:
        raise AIError("No Claude API key is set. Add one in Settings → AI integration.")
    try:
        resp = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            json={
                "model": model or DEFAULT_MODELS["anthropic"],
                "max_tokens": 1536,
                "system": system,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=timeout,
        )
    except httpx.HTTPError as exc:
        raise AIError(f"Could not reach the Claude API: {exc}") from exc
    if resp.status_code == 401:
        raise AIError("The Claude API rejected the API key (401). Check the key in Settings.")
    if resp.status_code == 429:
        raise AIError("The Claude API rate-limited this request (429). Try again shortly.")
    if resp.status_code != 200:
        raise AIError(f"The Claude API returned an error ({resp.status_code}): {_extract_error(resp)}")
    data = resp.json()
    try:
        return "".join(block.get("text", "") for block in data["content"]).strip()
    except (KeyError, TypeError) as exc:
        raise AIError("The Claude API returned an unexpected response shape.") from exc


def _ollama(system: str, prompt: str, model: str | None, base_url: str | None, timeout: float) -> str:
    base_url = (base_url or "http://localhost:11434").rstrip("/")
    try:
        resp = httpx.post(
            f"{base_url}/api/chat",
            json={
                "model": model or DEFAULT_MODELS["ollama"],
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "stream": False,
            },
            timeout=timeout,
        )
    except httpx.HTTPError as exc:
        raise AIError(
            f"Could not reach the local Ollama server at {base_url}: {exc}. "
            "Make sure Ollama is running and the model has been pulled (`ollama pull <model>`)."
        ) from exc
    if resp.status_code != 200:
        raise AIError(f"Ollama returned an error ({resp.status_code}): {_extract_error(resp)}")
    data = resp.json()
    try:
        return data["message"]["content"].strip()
    except (KeyError, TypeError) as exc:
        raise AIError("Ollama returned an unexpected response shape.") from exc
