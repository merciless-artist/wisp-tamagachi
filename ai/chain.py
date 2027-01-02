"""Wisp's AI provider chain: free tiers first (Groq, Gemini, NVIDIA, SambaNova,
OpenRouter), then ElectronHub."""

import logging
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any, Protocol

import aiohttp

import config
from ai.prompt import Prompt
from ai.session import SessionOwner
from wisp.rules import AI_MAX_OUTPUT_TOKENS, AI_PROVIDER_COOLDOWN, AI_TIMEOUT

__all__ = [
    "AIChain",
    "AllProvidersFailed",
    "ChatProvider",
    "GeminiProvider",
    "Prompt",
    "Provider",
    "ProviderError",
    "chain_from_config",
    "post_json",
]

log = logging.getLogger("wisp")

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
ELECTRONHUB_URL = "https://api.electronhub.ai/v1/chat/completions"
NVIDIA_URL = "https://integrate.api.nvidia.com/v1/chat/completions"
SAMBANOVA_URL = "https://api.sambanova.ai/v1/chat/completions"

# Groq sits behind Cloudflare, which refuses requests that have no User-Agent.
USER_AGENT = "WispBot/1.0"
ERROR_BODY_CHARS = 200
# Auth errors can echo part of a key, so their bodies are never kept.
AUTH_FAILURE_STATUSES = frozenset({401, 403})

# Wisp uses no thinking: a thinking model spends the output budget on its
# thoughts and can stop partway through his reply. Each provider is asked to
# skip thinking its own way.
GEMINI_NO_THINKING: Mapping[str, Any] = {"thinkingBudget": 0}
# Gemini 3 Flash-Lite takes a level instead, and this is its lowest.
GEMINI_LITE_THINKING: Mapping[str, Any] = {"thinkingLevel": "minimal"}
GROQ_OPTIONS: Mapping[str, Any] = {"reasoning_effort": "none"}
OPENROUTER_OPTIONS: Mapping[str, Any] = {"reasoning": {"enabled": False}}
ELECTRONHUB_OPTIONS: Mapping[str, Any] = {"reasoning_effort": "none"}
# gpt-oss models cannot switch thinking off, so they are asked to keep it short.
GPT_OSS_OPTIONS: Mapping[str, Any] = {"reasoning_effort": "low"}
# How each API says an answer stopped at the output limit.
GEMINI_CUT_OFF = "MAX_TOKENS"
CHAT_CUT_OFF = "length"
CUT_OFF_REASON = "cut off at the token limit"
# Providers whose names carry this answer light calls first.
LIGHT_MODEL_MARK = "flash-lite"

# ---
# Errors
# ---


class ProviderError(Exception):
    """One provider could not give an answer; the next one should be tried."""


class AllProvidersFailed(Exception):
    """Every provider in the chain failed, or the chain has none."""

    def __init__(self, failures: list[tuple[str, str]]) -> None:
        self.failures = failures
        if failures:
            detail = "; ".join(f"{name}: {reason}" for name, reason in failures)
        else:
            detail = "no AI providers are configured"
        super().__init__(detail)


# ---
# Providers
# ---


class Provider(Protocol):
    """Something that can turn a prompt into text."""

    name: str

    async def complete(self, session: aiohttp.ClientSession, prompt: Prompt) -> str:
        """Return the model's answer, or raise ProviderError."""
        ...


async def post_json(
    session: aiohttp.ClientSession,
    url: str,
    headers: dict[str, str],
    body: dict[str, Any],
) -> Any:
    """POST a JSON body and return the decoded reply.

    Every way this can go wrong is raised as a ProviderError. Keys travel in
    headers, never the URL, so a reason cannot leak one.
    """
    try:
        async with session.post(
            url, headers={**headers, "User-Agent": USER_AGENT}, json=body
        ) as response:
            if response.status in AUTH_FAILURE_STATUSES:
                raise ProviderError(f"HTTP {response.status}")
            if response.status != 200:
                text = await response.text()
                raise ProviderError(f"HTTP {response.status} {text[:ERROR_BODY_CHARS]}")
            return await response.json(content_type=None)
    except aiohttp.ClientError as error:
        raise ProviderError(f"{type(error).__name__}: {error}") from error
    except TimeoutError as error:
        raise ProviderError("timed out") from error
    except ValueError as error:
        raise ProviderError(f"reply was not JSON: {error}") from error


async def post_for_text(
    session: aiohttp.ClientSession,
    url: str,
    headers: dict[str, str],
    body: dict[str, Any],
    extract: Callable[[Any], str],
) -> str:
    """POST a JSON body and pull the answer out of the reply, or ProviderError."""
    data = await post_json(session, url, headers, body)
    try:
        answer = extract(data).strip()
    except (KeyError, IndexError, TypeError, ValueError, AttributeError) as error:
        raise ProviderError(
            f"unexpected reply shape: {type(error).__name__}"
        ) from error
    if not answer:
        raise ProviderError("empty text")
    return answer


class GeminiProvider:
    """Google's Gemini ``generateContent`` API."""

    def __init__(self, model: str, api_key: str, base_url: str = GEMINI_URL) -> None:
        self.name = f"gemini {model}"
        self._url = f"{base_url}/models/{model}:generateContent"
        self._api_key = api_key
        self._thinking = (
            GEMINI_LITE_THINKING if LIGHT_MODEL_MARK in model else GEMINI_NO_THINKING
        )

    async def complete(self, session: aiohttp.ClientSession, prompt: Prompt) -> str:
        """Ask Gemini; thought parts are left out of the answer."""
        body = {
            "systemInstruction": {"parts": [{"text": prompt.system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt.user}]}],
            "generationConfig": {
                "maxOutputTokens": AI_MAX_OUTPUT_TOKENS,
                "thinkingConfig": dict(self._thinking),
            },
        }
        return await post_for_text(
            session,
            self._url,
            {"x-goog-api-key": self._api_key},
            body,
            self.extract,
        )

    @staticmethod
    def extract(data: Any) -> str:
        candidate = data["candidates"][0]
        if candidate.get("finishReason") == GEMINI_CUT_OFF:
            raise ProviderError(CUT_OFF_REASON)
        parts = candidate["content"]["parts"]
        return "".join(
            part["text"] for part in parts if "text" in part and not part.get("thought")
        )


class ChatProvider:
    """An OpenAI-style chat completions API, such as Groq or OpenRouter.

    `options` are extra request fields this API needs, such as how it is told
    to skip thinking.
    """

    def __init__(
        self,
        name: str,
        url: str,
        model: str,
        api_key: str,
        options: Mapping[str, Any] | None = None,
    ) -> None:
        self.name = name
        self._url = url
        self._model = model
        self._api_key = api_key
        self._options = dict(options or {})

    async def complete(self, session: aiohttp.ClientSession, prompt: Prompt) -> str:
        """Ask the chat model for one reply."""
        body = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": prompt.system},
                {"role": "user", "content": prompt.user},
            ],
            "max_tokens": AI_MAX_OUTPUT_TOKENS,
            **self._options,
        }
        return await post_for_text(
            session,
            self._url,
            {"Authorization": f"Bearer {self._api_key}"},
            body,
            self._extract,
        )

    @staticmethod
    def _extract(data: Any) -> str:
        choice = data["choices"][0]
        if choice.get("finish_reason") == CHAT_CUT_OFF:
            raise ProviderError(CUT_OFF_REASON)
        content = choice["message"]["content"]
        if not isinstance(content, str):
            raise TypeError("content is not text")
        return content


# ---
# Chain
# ---


class AIChain(SessionOwner):
    """Tries each provider in turn and returns the first answer.

    A provider that fails is skipped for AI_PROVIDER_COOLDOWN, so one that is
    overloaded does not add its full timeout to every reply. Once closed, the
    chain answers nothing and never opens another HTTP session, so a request
    still running at shutdown cannot leave one unclosed.
    """

    def __init__(
        self,
        providers: Sequence[Provider],
        clock: Callable[[], float] = time.monotonic,
        light_first: Sequence[str] = (),
    ) -> None:
        super().__init__(AI_TIMEOUT)
        self.providers = tuple(providers)
        self.light_first = tuple(light_first)
        self._clock = clock
        self._cooling_until: dict[str, float] = {}

    def order(self, *, light: bool = False) -> tuple[Provider, ...]:
        """The providers in the order they are asked.

        A light call, such as a poke's reaction or a chime-in, asks the
        `light_first` providers first, so the scarcer free allowances higher
        up the chain are kept for members talking to him.
        """
        if not light or not self.light_first:
            return self.providers
        first = [p for p in self.providers if p.name in self.light_first]
        rest = [p for p in self.providers if p.name not in self.light_first]
        return (*first, *rest)

    async def complete(self, prompt: Prompt, *, light: bool = False) -> str:
        """Return the first provider's answer; raise AllProvidersFailed if none.

        If every provider is cooling down, it fails at once without asking any
        of them, so an outage cannot hold up every reply. Each answer is logged
        with the provider that gave it and how long it took; the prompt and
        the keys never are.
        """
        if self._closed:
            raise AllProvidersFailed([("chain", "closed for shutdown")])
        now = self._clock()
        ready = [
            provider
            for provider in self.order(light=light)
            if self._cooling_until.get(provider.name, 0.0) <= now
        ]
        if not ready:
            raise AllProvidersFailed(
                [(provider.name, "cooling down") for provider in self.providers]
            )
        session = self._open_session()
        failures: list[tuple[str, str]] = []
        for provider in ready:
            asked = self._clock()
            try:
                answer = await provider.complete(session, prompt)
            except ProviderError as error:
                log.warning(
                    "AI provider %s failed after %.1f s: %s",
                    provider.name,
                    self._clock() - asked,
                    error,
                )
                failures.append((provider.name, str(error)))
                self._cooling_until[provider.name] = (
                    self._clock() + AI_PROVIDER_COOLDOWN.total_seconds()
                )
            else:
                log.info(
                    "AI reply from %s in %.1f s", provider.name, self._clock() - asked
                )
                self._cooling_until.pop(provider.name, None)
                return answer
        raise AllProvidersFailed(failures)


def thinking_options(
    model: str, options: Mapping[str, Any] | None = None
) -> Mapping[str, Any] | None:
    """The options that keep `model` from thinking, given the API's usual ones."""
    if "gpt-oss" in model.lower():
        return GPT_OSS_OPTIONS
    return options


def _unique(models: Sequence[str | None], skip: Sequence[str | None] = ()) -> list[str]:
    """The models that are set, in order, without repeats or any in `skip`."""
    seen = {model for model in skip if model}
    kept: list[str] = []
    for model in models:
        if model and model not in seen:
            seen.add(model)
            kept.append(model)
    return kept


def chain_from_config() -> AIChain:
    """Build the chain from the environment, skipping providers that lack settings.

    Every free tier comes before ElectronHub, the one that costs money. Groq
    goes first, as the fastest, then its extra models, since each Groq model
    has its own daily allowance. Then the Gemini models (also one allowance
    each), NVIDIA, SambaNova and OpenRouter, whose free models all share one
    small allowance. Cloudflare is left out on purpose: its free allowance is
    kept for Wisp's drawings. Gemini's Flash-Lite models, which have the
    biggest free daily allowance, are asked first on light calls (see
    `AIChain.order`).
    """
    providers: list[Provider] = []
    if config.GROQ_API_KEY and config.GROQ_MODEL:
        providers.append(
            ChatProvider(
                "groq",
                GROQ_URL,
                config.GROQ_MODEL,
                config.GROQ_API_KEY,
                GROQ_OPTIONS,
            )
        )
    if config.GROQ_API_KEY:
        providers += [
            ChatProvider(
                f"groq {model}",
                GROQ_URL,
                model,
                config.GROQ_API_KEY,
                thinking_options(model, GROQ_OPTIONS),
            )
            for model in _unique(config.GROQ_EXTRA_MODELS, skip=[config.GROQ_MODEL])
        ]
    if config.GOOGLE_API_KEY:
        providers += [
            GeminiProvider(model, config.GOOGLE_API_KEY)
            for model in _unique(
                [
                    config.GOOGLE_FALLBACK_MODEL,
                    config.GOOGLE_CHAT_MODEL,
                    *config.GOOGLE_EXTRA_MODELS,
                ]
            )
        ]
    if config.NVIDIA_API_KEY and config.NVIDIA_MODEL:
        providers.append(
            ChatProvider(
                "nvidia",
                NVIDIA_URL,
                config.NVIDIA_MODEL,
                config.NVIDIA_API_KEY,
                thinking_options(config.NVIDIA_MODEL),
            )
        )
    if config.SAMBANOVA_API_KEY:
        providers += [
            ChatProvider(
                f"sambanova {model}",
                SAMBANOVA_URL,
                model,
                config.SAMBANOVA_API_KEY,
                thinking_options(model),
            )
            for model in _unique(config.SAMBANOVA_MODELS)
        ]
    if config.OPENROUTER_API_KEY and config.OPENROUTER_MODEL:
        providers.append(
            ChatProvider(
                "openrouter",
                OPENROUTER_URL,
                config.OPENROUTER_MODEL,
                config.OPENROUTER_API_KEY,
                OPENROUTER_OPTIONS,
            )
        )
    if config.ELECTRONHUB_API_KEY and config.ELECTRONHUB_MODEL:
        providers.append(
            ChatProvider(
                "electronhub",
                ELECTRONHUB_URL,
                config.ELECTRONHUB_MODEL,
                config.ELECTRONHUB_API_KEY,
                ELECTRONHUB_OPTIONS,
            )
        )
    light_first = [
        provider.name for provider in providers if LIGHT_MODEL_MARK in provider.name
    ]
    return AIChain(providers, light_first=light_first)
