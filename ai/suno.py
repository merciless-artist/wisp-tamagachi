"""Wisp's own Suno account, over Suno's MCP: his credits and the songs he makes.

He signs in once with `tools/suno_login.py`; the grant lives in `suno_auth`
and is refreshed here before it runs out.
"""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from typing import Any, Final

import aiohttp
import pymysql

from ai.chain import ERROR_BODY_CHARS, USER_AGENT, ProviderError
from ai.session import SessionOwner
from db.suno import SunoGrant, SunoRepo
from wisp.rules import SUNO_TIMEOUT, SUNO_WAITS

__all__ = [
    "MCP_URL",
    "OAUTH",
    "RESOURCE",
    "SongMaker",
    "open_mcp",
    "rpc",
]

RESOURCE: Final = "https://api.suno.com"
MCP_URL: Final = f"{RESOURCE}/mcp"
OAUTH: Final = "https://studio-api-prod.suno.com/api/v2/external/oauth"
_PROTOCOL: Final = "2025-06-18"
_REFRESH_EARLY: Final = timedelta(minutes=2)
_PLAYABLE: Final = frozenset({"streaming", "complete"})
_SONG_PAGE: Final = "https://suno.com/song/{}"

# ---
# Talking MCP
# ---


async def rpc(
    session: aiohttp.ClientSession,
    token: str,
    message: dict[str, Any],
    mcp_session: str | None,
) -> tuple[dict[str, Any] | None, str | None]:
    """Send one MCP message; return its answer (None for a notification) and
    the MCP session id Suno uses.

    Raises:
        ProviderError: Suno refused, or sent no answer it could read.
        aiohttp.ClientError: The request failed on the way.
    """
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json, text/event-stream",
        "User-Agent": USER_AGENT,
    }
    if mcp_session is not None:
        headers["Mcp-Session-Id"] = mcp_session
    async with session.post(MCP_URL, json=message, headers=headers) as response:
        body = await response.text()
        if response.status >= 400:
            raise ProviderError(f"HTTP {response.status} {body[:ERROR_BODY_CHARS]}")
        mcp_session = response.headers.get("Mcp-Session-Id", mcp_session)
        if "id" not in message:
            return None, mcp_session
        if response.content_type == "text/event-stream":
            events = [
                line[5:].strip()
                for line in body.splitlines()
                if line.startswith("data:") and line[5:].strip().startswith("{")
            ]
            if not events:
                raise ProviderError(f"no answer: {body[:ERROR_BODY_CHARS]}")
            body = events[-1]
    try:
        answer: dict[str, Any] = json.loads(body)
    except json.JSONDecodeError as error:
        raise ProviderError(f"unreadable answer: {body[:ERROR_BODY_CHARS]}") from error
    return answer, mcp_session


async def open_mcp(session: aiohttp.ClientSession, token: str) -> str | None:
    """Start an MCP session with Suno and return its id.

    Raises:
        ProviderError: Suno refused.
        aiohttp.ClientError: The request failed on the way.
    """
    _, mcp_session = await rpc(
        session,
        token,
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": _PROTOCOL,
                "capabilities": {},
                "clientInfo": {"name": "Wisp", "version": "1.0"},
            },
        },
        None,
    )
    await rpc(
        session,
        token,
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        mcp_session,
    )
    return mcp_session


def _first_object(texts: list[str]) -> dict[str, Any] | None:
    """The first text that starts with a JSON object, as that object.

    Suno can send the object and a sentence about it in one text or two,
    such as the song's ids and then "This may take...".
    """
    decoder = json.JSONDecoder()
    for text in texts:
        try:
            data, _ = decoder.raw_decode(text.lstrip())
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return data
    return None


def _tool_answer(answer: dict[str, Any] | None, tool: str) -> dict[str, Any]:
    """What a Suno tool sent back, as JSON.

    Raises:
        ProviderError: The call failed, or its answer has no JSON object.
    """
    if answer is None:
        raise ProviderError(f"{tool}: no answer")
    if "error" in answer:
        raise ProviderError(f"{tool}: {str(answer['error'])[:ERROR_BODY_CHARS]}")
    result = answer.get("result") or {}
    texts = [
        part.get("text", "")
        for part in result.get("content", [])
        if part.get("type") == "text"
    ]
    text = "".join(texts)
    if result.get("isError"):
        raise ProviderError(f"{tool}: {text[:ERROR_BODY_CHARS]}")
    structured = result.get("structuredContent")
    if isinstance(structured, dict):
        return structured
    data = _first_object(texts)
    if data is None:
        raise ProviderError(f"{tool}: {text[:ERROR_BODY_CHARS]}")
    return data


# ---
# Wisp's songs
# ---


class SongMaker(SessionOwner):
    """Wisp's Suno account: how many credits he has, and making a song.

    Every way it can fail is a ProviderError. Once closed, it opens no other
    HTTP session.
    """

    def __init__(self, grants: SunoRepo, timeout: timedelta = SUNO_TIMEOUT) -> None:
        super().__init__(timeout)
        self._grants = grants
        self._refreshing = asyncio.Lock()

    async def credits_left(self) -> int:
        """The song credits left on Wisp's Suno account; this spends none.

        Raises:
            ProviderError: He is not signed in, or Suno could not be asked.
        """
        usage = await self._call("account-usage", {})
        try:
            return int(usage["suno_account"]["credits_remaining"])
        except (KeyError, TypeError, ValueError) as error:
            raise ProviderError(f"account-usage: no credits in {usage}") from error

    async def make_song(self, description: str, key: str) -> str:
        """Make a song from `description` and return its Suno page.

        `key` makes the request safe to repeat: asked again with the same key,
        Suno hands back the first song instead of making and charging another.
        Waits until the song plays, SUNO_WAITS times at most.

        Raises:
            ProviderError: He is not signed in, Suno refused or failed the
                song, or it was still not playable after every wait.
        """
        made = await self._call(
            "audio-create", {"description": description, "idempotency_key": key}
        )
        clip_ids = made.get("clip_ids") or [made.get("id")]
        clip = clip_ids[0]
        if not isinstance(clip, str):
            raise ProviderError(f"audio-create: no song id in {made}")
        for _ in range(SUNO_WAITS):
            song = await self._call("audio-wait", {"id": clip})
            status = song.get("status")
            if status in _PLAYABLE:
                url = song.get("song_url")
                return url if isinstance(url, str) else _SONG_PAGE.format(clip)
            if status == "error":
                raise ProviderError(f"audio-wait: Suno failed the song: {song}")
        raise ProviderError(f"audio-wait: song {clip} still not playable")

    async def _call(self, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Call one Suno tool in a fresh MCP session and return its answer."""
        if self._closed:
            raise ProviderError("closed for shutdown")
        session = self._open_session()
        try:
            token = await self._token(session)
            mcp_session = await open_mcp(session, token)
            answer, _ = await rpc(
                session,
                token,
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": tool, "arguments": arguments},
                },
                mcp_session,
            )
        except aiohttp.ClientError as error:
            raise ProviderError(f"{tool}: {type(error).__name__}") from error
        except TimeoutError as error:
            raise ProviderError(f"{tool}: timed out") from error
        return _tool_answer(answer, tool)

    async def _token(self, session: aiohttp.ClientSession) -> str:
        """Wisp's access token, refreshed first when it is about to run out."""
        async with self._refreshing:
            try:
                grant = await self._grants.get()
            except pymysql.err.Error as error:
                raise ProviderError(f"reading the Suno sign-in: {error}") from error
            if grant is None:
                raise ProviderError("Wisp is not signed in to Suno")
            now = datetime.now(UTC)
            if grant.expires_at - _REFRESH_EARLY > now:
                return grant.access_token
            fresh = await self._refresh(session, grant, now)
            try:
                await self._grants.save(fresh, now)
            except pymysql.err.Error as error:
                raise ProviderError(f"saving the Suno sign-in: {error}") from error
            return fresh.access_token

    async def _refresh(
        self, session: aiohttp.ClientSession, grant: SunoGrant, now: datetime
    ) -> SunoGrant:
        """Trade the refresh token for a new access token."""
        async with session.post(
            f"{OAUTH}/token/",
            data={
                "grant_type": "refresh_token",
                "refresh_token": grant.refresh_token,
                "client_id": grant.client_id,
                "resource": RESOURCE,
            },
            headers={"User-Agent": USER_AGENT},
        ) as response:
            body = await response.text()
        if response.status >= 400:
            raise ProviderError(
                f"refreshing the Suno sign-in: HTTP {response.status} "
                f"{body[:ERROR_BODY_CHARS]}"
            )
        try:
            tokens: dict[str, Any] = json.loads(body)
            return SunoGrant(
                client_id=grant.client_id,
                access_token=tokens["access_token"],
                refresh_token=tokens.get("refresh_token") or grant.refresh_token,
                expires_at=now + timedelta(seconds=int(tokens["expires_in"])),
                scope=tokens.get("scope", grant.scope),
            )
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
            raise ProviderError(
                f"refreshing the Suno sign-in: {body[:ERROR_BODY_CHARS]}"
            ) from error
