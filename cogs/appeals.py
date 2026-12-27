"""Appeals from the ViiBeeZ card site, which WiSP sends on by direct message.

Someone kept out of the game writes an appeal on the site. WiSP picks new ones
up every APPEALS_EVERY and messages them to the one person the site names.
This is the only direct message he ever sends; Myra asked for it (Dec 27).

He proves who he is with a key he made up himself (`db.site_key`), which the
site ignores until it is approved there. The site keeps every appeal, so one
he could not send is still on its staff page.
"""

import asyncio
import logging
from typing import TYPE_CHECKING, Any, Final

import aiohttp
import discord
from discord.ext import commands, tasks

from db.site_key import SiteKeyRepo
from wisp.rules import APPEALS_EVERY, APPEALS_TIMEOUT
from wisp.text import MESSAGE_LIMIT, clip

if TYPE_CHECKING:
    from app import WispBot

log = logging.getLogger("wisp")

SITE: Final = "https://viibeez.viibr.workers.dev"
_CONTEXT: Final = "picking up appeals"
_NO_PING: Final = discord.AllowedMentions.none()


def appeal_text(appeal: dict[str, Any]) -> str:
    """The message that passes an appeal on: who wrote it, then their words."""
    name = discord.utils.escape_markdown(appeal["username"])
    return clip(
        f"♪ **{name}** (<@{appeal['user_id']}>) sent an appeal from the "
        f"ViiBeeZ card site:\n>>> {appeal['words']}",
        MESSAGE_LIMIT,
    )


class Appeals(commands.Cog):
    """Picks up new appeals every APPEALS_EVERY and sends each one on once."""

    def __init__(self, bot: "WispBot", site: str = SITE) -> None:
        self.bot = bot
        self._site = site
        self._session: aiohttp.ClientSession | None = None
        self._told: dict[int, bool] = {}

    async def cog_load(self) -> None:
        """Start looking."""
        self.appeals_loop.start()

    async def cog_unload(self) -> None:
        """Stop looking."""
        self.appeals_loop.cancel()
        if self._session is not None:
            await self._session.close()

    @tasks.loop(seconds=APPEALS_EVERY.total_seconds())
    async def appeals_loop(self) -> None:
        await self.run()

    @appeals_loop.before_loop
    async def _before_appeals_loop(self) -> None:
        await self.bot.wait_until_ready()

    @appeals_loop.error
    async def _on_appeals_loop_error(self, error: BaseException) -> None:
        await self.bot.report_error_everywhere(_CONTEXT, error)
        await asyncio.sleep(APPEALS_EVERY.total_seconds())
        self.appeals_loop.restart()

    async def run(self) -> None:
        """Send on every waiting appeal; what a bad connection stops waits its turn."""
        try:
            await self._send_waiting()
        except (aiohttp.ClientError, TimeoutError, discord.HTTPException) as error:
            log.warning("Appeals will wait: %s: %s", type(error).__name__, error)

    async def _send_waiting(self) -> None:
        """Send each waiting appeal, then tell the site how it went.

        An appeal already sent is not sent again when only telling the site
        failed.
        """
        session = await self._open()
        async with session.get("/api/bot/appeals") as reply:
            if reply.status == 403:
                log.info("The card site has not approved WiSP's key yet")
                return
            reply.raise_for_status()
            found = await reply.json()
        if found["to"] is None:
            return
        for appeal in found["appeals"]:
            number = appeal["id"]
            if number not in self._told:
                self._told[number] = await self._tell(int(found["to"]), appeal)
            result = {"id": number, "sent": self._told[number]}
            async with session.post("/api/bot/appeals", json=result) as reply:
                reply.raise_for_status()
            del self._told[number]

    async def _tell(self, reader_id: int, appeal: dict[str, Any]) -> bool:
        """Message an appeal to its reader; False when they can't be messaged."""
        try:
            reader = self.bot.get_user(reader_id) or await self.bot.fetch_user(
                reader_id
            )
            await reader.send(appeal_text(appeal), allowed_mentions=_NO_PING)
        except (discord.Forbidden, discord.NotFound) as error:
            log.warning("Could not send appeal %s on: %s", appeal["id"], error)
            return False
        return True

    async def _open(self) -> aiohttp.ClientSession:
        """The session that talks to the site, opened with WiSP's key on first use."""
        if self._session is None:
            key = await SiteKeyRepo(self.bot.db).get()
            self._session = aiohttp.ClientSession(
                self._site,
                headers={"Authorization": f"Bearer {key}", "Origin": self._site},
                timeout=aiohttp.ClientTimeout(total=APPEALS_TIMEOUT.total_seconds()),
            )
        return self._session


async def setup(bot: "WispBot") -> None:
    """Let WiSP pick up appeals."""
    await bot.add_cog(Appeals(bot))
