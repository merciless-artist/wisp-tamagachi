import asyncio
import gc
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Any

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

import config
from ai import chain
from ai.chain import (
    AIChain,
    AllProvidersFailed,
    ChatProvider,
    GeminiProvider,
    Prompt,
    Provider,
)
from wisp.rules import AI_PROVIDER_COOLDOWN

COOLDOWN = AI_PROVIDER_COOLDOWN.total_seconds()
PROMPT = Prompt("Be WiSP.", "Say hi.")
KEY = "secret-test-key"


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


Handler = Callable[[web.Request], Awaitable[web.StreamResponse]]

# ---
# Fake servers
# ---


@asynccontextmanager
async def serve(
    gemini: Handler | None = None, chat: Handler | None = None
) -> AsyncIterator[str]:
    """Run a local fake of the Gemini and chat endpoints; yield its base URL."""
    app = web.Application()
    if gemini is not None:
        app.router.add_post("/models/{model}:generateContent", gemini)
    if chat is not None:
        app.router.add_post("/chat/completions", chat)
    server = TestServer(app)
    await server.start_server()
    try:
        yield str(server.make_url("")).rstrip("/")
    finally:
        await server.close()


def gemini_reply(*parts: dict[str, Any]) -> web.Response:
    return web.json_response({"candidates": [{"content": {"parts": list(parts)}}]})


def chat_reply(content: str) -> web.Response:
    return web.json_response({"choices": [{"message": {"content": content}}]})


async def ask(provider: Provider) -> str:
    chain_of_one = AIChain([provider])
    try:
        return await chain_of_one.complete(PROMPT)
    finally:
        await chain_of_one.close()


# ---
# Gemini
# ---


async def test_gemini_text_joins_parts_and_skips_thoughts() -> None:
    async def handler(request: web.Request) -> web.Response:
        return gemini_reply(
            {"text": "pondering", "thought": True},
            {"text": "Hello, "},
            {"text": "friend."},
        )

    async with serve(gemini=handler) as url:
        assert await ask(GeminiProvider("m", KEY, url)) == "Hello, friend."


async def test_gemini_sends_the_key_as_a_header_not_in_the_url() -> None:
    seen: list[web.Request] = []
    bodies: list[dict[str, Any]] = []

    async def handler(request: web.Request) -> web.Response:
        seen.append(request)
        bodies.append(await request.json())
        return gemini_reply({"text": "ok"})

    async with serve(gemini=handler) as url:
        await ask(GeminiProvider("gem-model", KEY, url))

    request = seen[0]
    assert request.headers["x-goog-api-key"] == KEY
    assert KEY not in str(request.url)
    assert request.match_info["model"] == "gem-model"
    assert bodies[0] == {
        "systemInstruction": {"parts": [{"text": "Be WiSP."}]},
        "contents": [{"role": "user", "parts": [{"text": "Say hi."}]}],
        "generationConfig": {
            "maxOutputTokens": 1024,
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }


async def test_flash_lite_is_asked_for_the_lowest_thinking_level() -> None:
    bodies: list[dict[str, Any]] = []

    async def handler(request: web.Request) -> web.Response:
        bodies.append(await request.json())
        return gemini_reply({"text": "ok"})

    async with serve(gemini=handler) as url:
        await ask(GeminiProvider("gemini-3.5-flash-lite", KEY, url))

    assert bodies[0]["generationConfig"]["thinkingConfig"] == {
        "thinkingLevel": "minimal"
    }


async def test_a_gemini_answer_cut_off_at_the_limit_falls_through() -> None:
    async def cut_off(request: web.Request) -> web.Response:
        return web.json_response(
            {
                "candidates": [
                    {
                        "content": {"parts": [{"text": "trying not to :w"}]},
                        "finishReason": "MAX_TOKENS",
                    }
                ]
            }
        )

    async def whole(request: web.Request) -> web.Response:
        return chat_reply("A whole reply.")

    async with serve(gemini=cut_off, chat=whole) as url:
        ai = AIChain(
            [
                GeminiProvider("m", KEY, url),
                ChatProvider("groq", f"{url}/chat/completions", "big", KEY),
            ]
        )
        try:
            assert await ai.complete(PROMPT) == "A whole reply."
        finally:
            await ai.close()


def test_gemini_name_includes_the_model() -> None:
    assert GeminiProvider("flash-x", KEY).name == "gemini flash-x"


# ---
# Chat providers
# ---


async def test_chat_provider_reads_the_first_choice() -> None:
    seen: list[web.Request] = []
    bodies: list[dict[str, Any]] = []

    async def handler(request: web.Request) -> web.Response:
        seen.append(request)
        bodies.append(await request.json())
        return web.json_response(
            {
                "choices": [
                    {"message": {"content": "first"}},
                    {"message": {"content": "second"}},
                ]
            }
        )

    async with serve(chat=handler) as url:
        provider = ChatProvider("groq", f"{url}/chat/completions", "big", KEY)
        assert await ask(provider) == "first"

    assert seen[0].headers["Authorization"] == f"Bearer {KEY}"
    assert bodies[0] == {
        "model": "big",
        "messages": [
            {"role": "system", "content": "Be WiSP."},
            {"role": "user", "content": "Say hi."},
        ],
        "max_tokens": 1024,
    }


async def test_chat_provider_sends_its_options() -> None:
    bodies: list[dict[str, Any]] = []

    async def handler(request: web.Request) -> web.Response:
        bodies.append(await request.json())
        return chat_reply("ok")

    async with serve(chat=handler) as url:
        provider = ChatProvider(
            "groq", f"{url}/chat/completions", "big", KEY, {"reasoning_effort": "none"}
        )
        await ask(provider)

    assert bodies[0]["reasoning_effort"] == "none"
    assert bodies[0]["max_tokens"] == 1024


async def test_a_chat_answer_cut_off_at_the_limit_falls_through() -> None:
    async def cut_off(request: web.Request) -> web.Response:
        return web.json_response(
            {
                "choices": [
                    {"message": {"content": "scratch :w"}, "finish_reason": "length"}
                ]
            }
        )

    async def whole(request: web.Request) -> web.Response:
        return gemini_reply({"text": "A whole reply."})

    async with serve(gemini=whole, chat=cut_off) as url:
        ai = AIChain(
            [
                ChatProvider("groq", f"{url}/chat/completions", "big", KEY),
                GeminiProvider("m", KEY, url),
            ]
        )
        try:
            assert await ai.complete(PROMPT) == "A whole reply."
        finally:
            await ai.close()


async def test_a_finished_chat_answer_is_used() -> None:
    async def handler(request: web.Request) -> web.Response:
        return web.json_response(
            {"choices": [{"message": {"content": "Done."}, "finish_reason": "stop"}]}
        )

    async with serve(chat=handler) as url:
        assert await ask(ChatProvider("g", f"{url}/chat/completions", "m", KEY)) == (
            "Done."
        )


async def test_every_request_sends_a_user_agent() -> None:
    agents: list[str | None] = []

    async def gemini(request: web.Request) -> web.Response:
        agents.append(request.headers.get("User-Agent"))
        return gemini_reply({"text": "ok"})

    async def chat(request: web.Request) -> web.Response:
        agents.append(request.headers.get("User-Agent"))
        return chat_reply("ok")

    async with serve(gemini=gemini, chat=chat) as url:
        await ask(GeminiProvider("m", KEY, url))
        await ask(ChatProvider("groq", f"{url}/chat/completions", "big", KEY))

    assert agents == ["WispBot/1.0", "WispBot/1.0"]


# ---
# Falling through
# ---


async def test_chain_falls_through_to_the_next_provider_on_http_500() -> None:
    async def broken(request: web.Request) -> web.Response:
        return web.Response(status=500, text="boom")

    async def working(request: web.Request) -> web.Response:
        return chat_reply("from the second")

    async with serve(gemini=broken, chat=working) as url:
        ai = AIChain(
            [
                GeminiProvider("m", KEY, url),
                ChatProvider("groq", f"{url}/chat/completions", "big", KEY),
            ]
        )
        try:
            assert await ai.complete(PROMPT) == "from the second"
        finally:
            await ai.close()


async def test_chain_falls_through_on_bad_json_and_empty_text() -> None:
    async def not_json(request: web.Request) -> web.Response:
        return web.Response(text="<html>nope</html>")

    async def wrong_shape(request: web.Request) -> web.Response:
        return web.json_response({"candidates": []})

    async def empty(request: web.Request) -> web.Response:
        return gemini_reply({"text": "  "}, {"text": "hidden", "thought": True})

    async def working(request: web.Request) -> web.Response:
        return chat_reply("finally")

    async with (
        serve(gemini=not_json, chat=working) as url,
        serve(gemini=wrong_shape) as shape_url,
        serve(gemini=empty) as empty_url,
    ):
        ai = AIChain(
            [
                GeminiProvider("a", KEY, url),
                GeminiProvider("b", KEY, shape_url),
                GeminiProvider("c", KEY, empty_url),
                ChatProvider("groq", f"{url}/chat/completions", "big", KEY),
            ]
        )
        try:
            assert await ai.complete(PROMPT) == "finally"
        finally:
            await ai.close()


async def test_chain_falls_through_on_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(chain, "AI_TIMEOUT", timedelta(milliseconds=100))

    async def slow(request: web.Request) -> web.Response:
        await asyncio.sleep(5)
        return gemini_reply({"text": "too late"})

    async def working(request: web.Request) -> web.Response:
        return chat_reply("on time")

    async with serve(gemini=slow, chat=working) as url:
        ai = AIChain(
            [
                GeminiProvider("m", KEY, url),
                ChatProvider("groq", f"{url}/chat/completions", "big", KEY),
            ]
        )
        try:
            assert await ai.complete(PROMPT) == "on time"
        finally:
            await ai.close()


async def test_connection_refused_falls_through() -> None:
    async def working(request: web.Request) -> web.Response:
        return chat_reply("still here")

    async with serve(chat=working) as url:
        async with serve() as dead_url:
            pass
        ai = AIChain(
            [
                ChatProvider("dead", f"{dead_url}/chat/completions", "big", KEY),
                ChatProvider("live", f"{url}/chat/completions", "big", KEY),
            ]
        )
        try:
            assert await ai.complete(PROMPT) == "still here"
        finally:
            await ai.close()


# ---
# Cooldown
# ---


class CountingPair:
    """Two fake servers' worth of endpoints that count requests and can be broken."""

    def __init__(self) -> None:
        self.first_requests = 0
        self.second_requests = 0
        self.first_status = 500
        self.second_status = 200

    async def first(self, request: web.Request) -> web.Response:
        self.first_requests += 1
        if self.first_status != 200:
            return web.Response(status=self.first_status, text="down")
        return gemini_reply({"text": "from first"})

    async def second(self, request: web.Request) -> web.Response:
        self.second_requests += 1
        if self.second_status != 200:
            return web.Response(status=self.second_status, text="also down")
        return chat_reply("from second")


async def test_failed_provider_is_skipped_during_cooldown() -> None:
    pair = CountingPair()
    clock = FakeClock()
    async with serve(gemini=pair.first, chat=pair.second) as url:
        ai = AIChain(
            [
                GeminiProvider("m", KEY, url),
                ChatProvider("groq", f"{url}/chat/completions", "big", KEY),
            ],
            clock=clock,
        )
        try:
            assert await ai.complete(PROMPT) == "from second"
            clock.now += COOLDOWN - 1
            assert await ai.complete(PROMPT) == "from second"
        finally:
            await ai.close()

    assert pair.first_requests == 1
    assert pair.second_requests == 2


async def test_cooled_down_provider_is_tried_again() -> None:
    pair = CountingPair()
    clock = FakeClock()
    async with serve(gemini=pair.first, chat=pair.second) as url:
        ai = AIChain(
            [
                GeminiProvider("m", KEY, url),
                ChatProvider("groq", f"{url}/chat/completions", "big", KEY),
            ],
            clock=clock,
        )
        try:
            assert await ai.complete(PROMPT) == "from second"
            pair.first_status = 200
            clock.now += COOLDOWN + 1
            assert await ai.complete(PROMPT) == "from first"
            assert await ai.complete(PROMPT) == "from first"
        finally:
            await ai.close()

    assert pair.first_requests == 3
    assert pair.second_requests == 1


async def test_all_cooling_down_fails_at_once_without_asking_anyone() -> None:
    pair = CountingPair()
    pair.second_status = 503
    clock = FakeClock()
    async with serve(gemini=pair.first, chat=pair.second) as url:
        ai = AIChain(
            [
                GeminiProvider("m", KEY, url),
                ChatProvider("groq", f"{url}/chat/completions", "big", KEY),
            ],
            clock=clock,
        )
        try:
            with pytest.raises(AllProvidersFailed):
                await ai.complete(PROMPT)
            with pytest.raises(AllProvidersFailed) as raised:
                await ai.complete(PROMPT)
            clock.now += COOLDOWN + 1
            pair.first_status = 200
            assert await ai.complete(PROMPT) == "from first"
        finally:
            await ai.close()

    assert pair.first_requests == 2
    assert pair.second_requests == 1
    assert raised.value.failures == [
        ("gemini m", "cooling down"),
        ("groq", "cooling down"),
    ]


# ---
# Failure
# ---


async def test_all_providers_failing_raises_with_every_reason() -> None:
    async def broken(request: web.Request) -> web.Response:
        return web.Response(status=503, text="overloaded " + "x" * 400)

    async def empty(request: web.Request) -> web.Response:
        return chat_reply("")

    async with serve(gemini=broken, chat=empty) as url:
        ai = AIChain(
            [
                GeminiProvider("m", KEY, url),
                ChatProvider("groq", f"{url}/chat/completions", "big", KEY),
            ]
        )
        try:
            with pytest.raises(AllProvidersFailed) as raised:
                await ai.complete(PROMPT)
        finally:
            await ai.close()

    failures = raised.value.failures
    assert [name for name, _ in failures] == ["gemini m", "groq"]
    status_reason = failures[0][1]
    assert status_reason.startswith("HTTP 503 overloaded")
    assert len(status_reason) == len("HTTP 503 ") + 200
    assert "empty" in failures[1][1]
    text = str(raised.value)
    assert "gemini m" in text and "groq" in text and status_reason in text
    assert KEY not in text


async def test_auth_failure_reasons_never_include_the_response_body() -> None:
    fragment = "sk-live-abcd1234"

    async def unauthorized(request: web.Request) -> web.Response:
        return web.Response(status=401, text=f"Invalid API key: {fragment}")

    async def forbidden(request: web.Request) -> web.Response:
        return web.Response(status=403, text=f"Key {fragment} not allowed")

    async with serve(gemini=unauthorized, chat=forbidden) as url:
        ai = AIChain(
            [
                GeminiProvider("m", KEY, url),
                ChatProvider("groq", f"{url}/chat/completions", "big", KEY),
            ]
        )
        try:
            with pytest.raises(AllProvidersFailed) as raised:
                await ai.complete(PROMPT)
        finally:
            await ai.close()

    assert raised.value.failures == [("gemini m", "HTTP 401"), ("groq", "HTTP 403")]
    assert fragment not in str(raised.value)


async def test_empty_chain_raises() -> None:
    ai = AIChain([])
    with pytest.raises(AllProvidersFailed) as raised:
        await ai.complete(PROMPT)
    assert raised.value.failures == []
    assert "no AI providers" in str(raised.value)
    await ai.close()


async def test_close_without_a_request_is_safe_and_repeatable() -> None:
    ai = AIChain([])
    await ai.close()
    await ai.close()


@pytest.mark.filterwarnings(
    "error::ResourceWarning", "error::pytest.PytestUnraisableExceptionWarning"
)
async def test_a_closed_chain_opens_no_new_session() -> None:
    requests = 0

    async def answer(request: web.Request) -> web.Response:
        nonlocal requests
        requests += 1
        return chat_reply("hi")

    async with serve(chat=answer) as url:
        ai = AIChain([ChatProvider("groq", f"{url}/chat/completions", "big", KEY)])
        assert await ai.complete(PROMPT) == "hi"
        await ai.close()

        with pytest.raises(AllProvidersFailed, match="closed"):
            await ai.complete(PROMPT)
        gc.collect()

    assert requests == 1


async def test_each_answer_is_logged_with_its_provider_and_time(
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def broken(request: web.Request) -> web.Response:
        return web.Response(status=500, text="boom")

    async def working(request: web.Request) -> web.Response:
        return chat_reply("from groq")

    clock = FakeClock()
    async with serve(gemini=broken, chat=working) as url:
        ai = AIChain(
            [
                GeminiProvider("m", KEY, url),
                ChatProvider("groq", f"{url}/chat/completions", "big", KEY),
            ],
            clock=clock,
        )
        try:
            with caplog.at_level(logging.INFO, logger="wisp"):
                assert await ai.complete(PROMPT) == "from groq"
        finally:
            await ai.close()

    messages = [record.getMessage() for record in caplog.records]
    assert "AI reply from groq in 0.0 s" in messages
    assert any(
        message.startswith("AI provider gemini m failed after 0.0 s")
        for message in messages
    )
    assert not any(
        KEY in message or PROMPT.user in message or PROMPT.system in message
        for message in messages
    )


# ---
# Configuration
# ---


@pytest.fixture(autouse=True)
def no_new_providers(monkeypatch: pytest.MonkeyPatch) -> None:
    """Start each test with the extra models and new providers switched off."""
    monkeypatch.setattr(config, "GROQ_EXTRA_MODELS", ())
    monkeypatch.setattr(config, "GOOGLE_EXTRA_MODELS", ())
    monkeypatch.setattr(config, "NVIDIA_API_KEY", None)
    monkeypatch.setattr(config, "SAMBANOVA_API_KEY", None)


def test_chain_from_config_skips_providers_without_keys(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name in (
        "GOOGLE_API_KEY",
        "GOOGLE_CHAT_MODEL",
        "GOOGLE_FALLBACK_MODEL",
        "OPENROUTER_API_KEY",
        "OPENROUTER_MODEL",
        "ELECTRONHUB_API_KEY",
        "ELECTRONHUB_MODEL",
    ):
        monkeypatch.setattr(config, name, None)
    monkeypatch.setattr(config, "GROQ_API_KEY", KEY)
    monkeypatch.setattr(config, "GROQ_MODEL", "big")

    assert [p.name for p in chain.chain_from_config().providers] == ["groq"]


def test_chain_from_config_orders_every_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    values = {
        "GOOGLE_API_KEY": KEY,
        "GOOGLE_CHAT_MODEL": "primary",
        "GOOGLE_FALLBACK_MODEL": "backup",
        "GROQ_API_KEY": KEY,
        "GROQ_MODEL": "big",
        "OPENROUTER_API_KEY": KEY,
        "OPENROUTER_MODEL": "free",
        "ELECTRONHUB_API_KEY": KEY,
        "ELECTRONHUB_MODEL": "last",
    }
    for name, value in values.items():
        monkeypatch.setattr(config, name, value)

    names = [p.name for p in chain.chain_from_config().providers]
    assert names == [
        "groq",
        "gemini backup",
        "gemini primary",
        "openrouter",
        "electronhub",
    ]


def test_chain_from_config_needs_a_model_as_well_as_a_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(config, "GOOGLE_API_KEY", KEY)
    monkeypatch.setattr(config, "GOOGLE_CHAT_MODEL", "primary")
    monkeypatch.setattr(config, "GOOGLE_FALLBACK_MODEL", None)
    for name in (
        "GROQ_API_KEY",
        "GROQ_MODEL",
        "OPENROUTER_API_KEY",
        "ELECTRONHUB_API_KEY",
    ):
        monkeypatch.setattr(config, name, None)
    monkeypatch.setattr(config, "OPENROUTER_MODEL", "free")
    monkeypatch.setattr(config, "ELECTRONHUB_MODEL", "last")

    names = [p.name for p in chain.chain_from_config().providers]
    assert names == ["gemini primary"]


async def test_chain_from_config_asks_every_chat_provider_not_to_think(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bodies: list[dict[str, Any]] = []

    async def handler(request: web.Request) -> web.Response:
        bodies.append(await request.json())
        return web.json_response({"error": "busy"}, status=500)

    async with serve(chat=handler) as url:
        monkeypatch.setattr(chain, "GROQ_URL", f"{url}/chat/completions")
        monkeypatch.setattr(chain, "OPENROUTER_URL", f"{url}/chat/completions")
        monkeypatch.setattr(chain, "ELECTRONHUB_URL", f"{url}/chat/completions")
        for name, value in {
            "GROQ_API_KEY": KEY,
            "GROQ_MODEL": "big",
            "OPENROUTER_API_KEY": KEY,
            "OPENROUTER_MODEL": "free",
            "ELECTRONHUB_API_KEY": KEY,
            "ELECTRONHUB_MODEL": "last",
            "GOOGLE_API_KEY": None,
        }.items():
            monkeypatch.setattr(config, name, value)
        ai = chain.chain_from_config()
        try:
            with pytest.raises(AllProvidersFailed):
                await ai.complete(PROMPT)
        finally:
            await ai.close()

    assert bodies[0]["reasoning_effort"] == "none"
    assert bodies[1]["reasoning"] == {"enabled": False}
    assert bodies[2]["reasoning_effort"] == "none"


def test_chain_from_config_orders_the_free_providers_before_electronhub(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    values: dict[str, Any] = {
        "GOOGLE_API_KEY": KEY,
        "GOOGLE_CHAT_MODEL": "primary",
        "GOOGLE_FALLBACK_MODEL": "backup",
        "GOOGLE_EXTRA_MODELS": ("lite", "primary"),
        "GROQ_API_KEY": KEY,
        "GROQ_MODEL": "big",
        "GROQ_EXTRA_MODELS": ("big", "openai/gpt-oss-120b", "qwen"),
        "NVIDIA_API_KEY": KEY,
        "NVIDIA_MODEL": "llama",
        "SAMBANOVA_API_KEY": KEY,
        "SAMBANOVA_MODELS": ("gemma", "gpt-oss-120b"),
        "OPENROUTER_API_KEY": KEY,
        "OPENROUTER_MODEL": "free",
        "ELECTRONHUB_API_KEY": KEY,
        "ELECTRONHUB_MODEL": "last",
    }
    for name, value in values.items():
        monkeypatch.setattr(config, name, value)

    names = [p.name for p in chain.chain_from_config().providers]
    assert names == [
        "groq",
        "groq openai/gpt-oss-120b",
        "groq qwen",
        "gemini backup",
        "gemini primary",
        "gemini lite",
        "nvidia",
        "sambanova gemma",
        "sambanova gpt-oss-120b",
        "openrouter",
        "electronhub",
    ]


def test_chain_from_config_skips_new_providers_without_keys(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name in (
        "GOOGLE_API_KEY",
        "GROQ_API_KEY",
        "OPENROUTER_API_KEY",
        "ELECTRONHUB_API_KEY",
    ):
        monkeypatch.setattr(config, name, None)
    monkeypatch.setattr(config, "GROQ_EXTRA_MODELS", ("qwen",))
    monkeypatch.setattr(config, "GOOGLE_EXTRA_MODELS", ("lite",))
    monkeypatch.setattr(config, "SAMBANOVA_MODELS", ("gemma",))

    assert chain.chain_from_config().providers == ()


async def test_new_providers_send_their_keys_and_keep_gpt_oss_thinking_low(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[tuple[str, dict[str, Any]]] = []

    async def handler(request: web.Request) -> web.Response:
        seen.append((request.headers["Authorization"], await request.json()))
        return web.json_response({"error": "busy"}, status=500)

    async with serve(chat=handler) as url:
        for name in ("GROQ_URL", "NVIDIA_URL", "SAMBANOVA_URL"):
            monkeypatch.setattr(chain, name, f"{url}/chat/completions")
        for name, value in {
            "GROQ_API_KEY": "groq-key",
            "GROQ_MODEL": None,
            "GROQ_EXTRA_MODELS": ("qwen", "openai/gpt-oss-20b"),
            "NVIDIA_API_KEY": "nvidia-key",
            "NVIDIA_MODEL": "llama",
            "SAMBANOVA_API_KEY": "samba-key",
            "SAMBANOVA_MODELS": ("gemma", "gpt-oss-120b"),
            "GOOGLE_API_KEY": None,
            "OPENROUTER_API_KEY": None,
            "ELECTRONHUB_API_KEY": None,
        }.items():
            monkeypatch.setattr(config, name, value)
        ai = chain.chain_from_config()
        try:
            with pytest.raises(AllProvidersFailed):
                await ai.complete(PROMPT)
        finally:
            await ai.close()

    assert [(auth, body["model"]) for auth, body in seen] == [
        ("Bearer groq-key", "qwen"),
        ("Bearer groq-key", "openai/gpt-oss-20b"),
        ("Bearer nvidia-key", "llama"),
        ("Bearer samba-key", "gemma"),
        ("Bearer samba-key", "gpt-oss-120b"),
    ]
    efforts = [body.get("reasoning_effort") for _, body in seen]
    assert efforts == ["none", "low", None, None, "low"]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, ("a", "b")),
        ("", ("a", "b")),
        (" x , ,y ", ("x", "y")),
        ("None", ()),
    ],
)
def test_model_lists_read_from_the_environment(
    monkeypatch: pytest.MonkeyPatch, raw: str | None, expected: tuple[str, ...]
) -> None:
    if raw is None:
        monkeypatch.delenv("WISP_TEST_MODELS", raising=False)
    else:
        monkeypatch.setenv("WISP_TEST_MODELS", raw)
    assert config._models("WISP_TEST_MODELS", "a,b") == expected


def test_flash_lite_answers_light_calls_first(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name, value in {
        "GOOGLE_API_KEY": KEY,
        "GOOGLE_CHAT_MODEL": "primary",
        "GOOGLE_FALLBACK_MODEL": None,
        "GOOGLE_EXTRA_MODELS": ("gemini-3.5-flash-lite",),
        "GROQ_API_KEY": KEY,
        "GROQ_MODEL": "big",
        "GROQ_EXTRA_MODELS": (),
        "NVIDIA_API_KEY": None,
        "SAMBANOVA_API_KEY": None,
        "OPENROUTER_API_KEY": None,
        "ELECTRONHUB_API_KEY": None,
    }.items():
        monkeypatch.setattr(config, name, value)

    ai = chain.chain_from_config()
    lite = "gemini gemini-3.5-flash-lite"
    assert [p.name for p in ai.order()] == ["groq", "gemini primary", lite]
    assert [p.name for p in ai.order(light=True)] == [lite, "groq", "gemini primary"]
