"""Wisp: a Discord Tamagotchi fed by the tracks a server shares."""

import asyncio
import logging
import sys
from typing import TYPE_CHECKING, Any, Final

import aiohttp
import discord
import pymysql
from discord import app_commands
from discord.ext import commands

import config
from ai.chain import chain_from_config
from ai.embedding import embedder_from_config
from ai.images import images_from_config
from ai.suno import SongMaker
from ai.vision import vision_from_config
from cogs.assets import gift_emoji_art
from cogs.channels import in_channel, may_post_in, where_of
from cogs.groups import wisp, wispadmin
from cogs.lifetest_runs import LifeTestRun
from cogs.share_links import ShareLinkResolver
from cogs.speech import HouseTalk
from cogs.staff import (
    cannot_see_line,
    command_context,
    command_prefix,
    is_bare_prefix,
    is_known_staff,
    reply,
    staff_check,
    staff_menu,
    unseen_channel,
    usage_line,
)
from db.activity import ActivityRepo
from db.badges import BadgeRepo
from db.beta import BetaRepo
from db.cravings import CravingRepo
from db.database import Database, unreachable
from db.drawings import DrawingRepo
from db.gifts import GiftRepo
from db.keepsakes import KeepsakeRepo
from db.lives import LifeRepo
from db.lunchbox import WispLunchboxRepo
from db.magazines import MagazineRepo
from db.moody import MoodyRepo
from db.notes import NoteRepo
from db.players import PlayerRepo
from db.polls import PollRepo
from db.races import RaceRepo
from db.schema import create_tables
from db.settings import SettingsRepo
from db.slots import SlotRepo
from db.story import LifeStoryRepo
from db.suno import SunoRepo
from db.viibeez import ViiBeeRepo
from wisp.limits import (
    BUTTON_NUDGE,
    AIGate,
    GameGate,
    Limits,
    PressGate,
    limits_from_json,
)
from wisp.lines import LinePicker
from wisp.memories import MemoryStoreError
from wisp.rules import STARTUP_RETRY
from wisp.text import MESSAGE_LIMIT, USER_ERROR, clip

if TYPE_CHECKING:
    from db.memories import MemoryStore

log = logging.getLogger("wisp")

EXTENSIONS: tuple[str, ...] = (
    "cogs.studio",
    "cogs.boards",
    "cogs.players",
    "cogs.gifts",
    "cogs.snacks",
    "cogs.vault",
    "cogs.help_pings",
    "cogs.beta",
    "cogs.wisp_lunchbox",
    "cogs.craving",
    "cogs.slots",
    "cogs.viibeez",
    "cogs.appeals",
    # Music Fest Race is turned off for now (Myra, Dec 14). Uncomment to bring
    # it back: the race loop, its staff commands and its buttons all come back.
    # "cogs.race",
    "cogs.rhyme_duel",
    "cogs.interaction",
    "cogs.feeding",
    "cogs.moody",
    "cogs.moody_staff",
    "cogs.conversation",
    "cogs.chores",
    "cogs.life_loop",
    "cogs.lifetester",
    "cogs.drawings",
    "cogs.discipline",
    "cogs.limits",
    "cogs.polls",
    "cogs.launch",
    "cogs.staff",
)

_NO_PING: Final = discord.AllowedMentions.none()

# ---
# Command tree
# ---


def wrong_place(places: list[int]) -> str:
    """Tell a member which of Wisp's channels his commands work in."""
    where = " and ".join(f"<#{place}>" for place in places)
    return f"♪ WiSP's commands only work in {where}."


class WispTree(app_commands.CommandTree["WispBot"]):
    """Command tree that keeps /wisp in Wisp's channels and reports failures."""

    async def interaction_check(
        self, interaction: discord.Interaction["WispBot"], /
    ) -> bool:
        """Let members' /wisp commands run only in Wisp's House and Studio.

        Anywhere else the member is told where to use them and the command
        does not run. Threads and posts inside the House or the Studio count.
        Before staff set Wisp up, his commands work in any channel.
        """
        command = interaction.command
        if (
            interaction.guild_id is None
            or not isinstance(command, app_commands.Command)
            or (command.root_parent or command) is not wisp
        ):
            return True
        context = f"/{command.qualified_name}"
        try:
            settings = await self.client.settings.get(interaction.guild_id)
        except pymysql.err.Error as error:
            await self._reply(interaction, USER_ERROR, context)
            await self.client.report_error(
                interaction.guild, context, error, where=where_of(interaction)
            )
            return False
        places = [
            place
            for place in (settings.house_channel_id, settings.studio_forum_id)
            if place is not None
        ]
        if not places or any(in_channel(interaction.channel, p) for p in places):
            return True
        await self._reply(interaction, wrong_place(places), context)
        return False

    async def on_error(
        self,
        interaction: discord.Interaction["WispBot"],
        error: app_commands.AppCommandError,
    ) -> None:
        """Tell the user the command failed and post the error.

        The error is posted in the channel or thread the command was used in.
        The /wispadmin commands turn non-staff away themselves, so no failure
        that reaches here is a refusal. A channel option Wisp can't see is
        not a failure: the user is told privately which channel it was.
        """
        command = interaction.command
        context = f"/{command.qualified_name}" if command else "an interaction"
        if isinstance(error, app_commands.TransformerError) and isinstance(
            error.value, (app_commands.AppCommandChannel, app_commands.AppCommandThread)
        ):
            await self._reply(
                interaction, cannot_see_line(error.value.mention), context
            )
            return
        cause = (
            error.original
            if isinstance(error, app_commands.CommandInvokeError)
            else error
        )
        await self._reply(interaction, USER_ERROR, context)
        await self.client.report_error(
            interaction.guild, context, cause, where=where_of(interaction)
        )

    async def _reply(
        self, interaction: discord.Interaction["WispBot"], text: str, context: str
    ) -> None:
        """Send an ephemeral message; a failure to send is logged, never raised."""
        try:
            if interaction.response.is_done():
                await interaction.followup.send(text, ephemeral=True)
            else:
                await interaction.response.send_message(text, ephemeral=True)
        except discord.DiscordException:
            log.exception("Could not reply to the user in %s", context)


# ---
# Bot
# ---


class WispBot(commands.Bot):
    """The bot: shared storage, Wisp's voice, error reporting and per-guild locks.

    Staff commands are typed as `!wisp <command>`; a mention of Wisp is talk,
    never a command.
    """

    def __init__(self) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        intents.dm_messages = False
        intents.dm_reactions = False
        intents.dm_typing = False
        super().__init__(
            command_prefix=command_prefix,
            intents=intents,
            help_command=None,
            tree_cls=WispTree,
            allowed_mentions=discord.AllowedMentions.none(),
            case_insensitive=True,
            strip_after_prefix=True,
        )
        self.add_check(staff_check, call_once=True)
        self.db = Database(config.TABLE_PREFIX)
        self.settings = SettingsRepo(self.db)
        self.lives = LifeRepo(self.db)
        self.players = PlayerRepo(self.db)
        self.activity_log = ActivityRepo(self.db)
        self.keepsakes = KeepsakeRepo(self.db)
        self.notes = NoteRepo(self.db)
        self.story = LifeStoryRepo(self.db)
        self.wisp_lunchbox = WispLunchboxRepo(self.db)
        self.gifts = GiftRepo(self.db)
        self.badges = BadgeRepo(self.db)
        self.magazines = MagazineRepo(self.db)
        self.drawings = DrawingRepo(self.db)
        self.cravings = CravingRepo(self.db)
        self.moody = MoodyRepo(self.db)
        self.beta = BetaRepo(self.db)
        self.races = RaceRepo(self.db)
        self.slots = SlotRepo(self.db)
        self.viibeez = ViiBeeRepo(self.db)
        self.polls = PollRepo(self.db)
        self.songs = SongMaker(SunoRepo(self.db))
        self.ai = chain_from_config()
        self.vision = vision_from_config()
        self.embedder = embedder_from_config()
        self.memory: MemoryStore | None = None
        self.images = images_from_config()
        self.share_links = ShareLinkResolver()
        self.lines = LinePicker()
        self.talk = HouseTalk()
        self.ai_gate = AIGate()
        self.press_gate = PressGate()
        self.game_gate = GameGate()
        self._held_back: set[asyncio.Task[None]] = set()
        self.emojis_by_name: dict[str, discord.Emoji] = {}
        self._missing_emojis: set[str] = set()
        self.failing_displays: set[tuple[int, str]] = set()
        self.display_locks: dict[tuple[int, str], asyncio.Lock] = {}
        self.shown_images: dict[tuple[int, str], tuple[int, str]] = {}
        self.room_games: set[tuple[int, int]] = set()
        self.room_locks: dict[tuple[int, int], asyncio.Lock] = {}
        self.test_runs: dict[int, LifeTestRun] = {}
        self._guild_locks: dict[int, asyncio.Lock] = {}
        self._drawing_locks: dict[int, asyncio.Lock] = {}
        self._startup_reports: list[tuple[str, str]] = []

    async def setup_hook(self) -> None:
        """Connect storage, fetch emojis, load the cogs and sync the commands.

        The cogs attach their slash commands to the shared groups as they
        load, so the groups join the command tree only once all of them are in.
        Most staff commands are text commands and are never synced. A cog that
        fails to load is logged now and posted in Wisp's House once ready.
        """
        self._gate_presses()
        await self._connect_database()
        await create_tables(self.db)
        log.info("Database ready")
        await self._open_memory()
        self.emojis_by_name = {
            emoji.name: emoji for emoji in await self.fetch_application_emojis()
        }
        await self._upload_gift_emojis()
        for extension in EXTENSIONS:
            try:
                await self.load_extension(extension)
            except commands.ExtensionError as error:
                context = f"loading {extension}"
                log.error("Error in %s", context, exc_info=error)
                self._startup_reports.append((context, _report_line(context, error)))
        self.tree.add_command(wisp)
        self.tree.add_command(wispadmin)
        synced = await self.tree.sync()
        log.info("Synced %d commands", len(synced))

    async def _upload_gift_emojis(self) -> None:
        """Upload the gift emojis the application lacks, from the gifts' pictures.

        A refused upload is only logged: that gift shows by name alone.
        """
        for name, path in gift_emoji_art().items():
            if name in self.emojis_by_name:
                continue
            try:
                self.emojis_by_name[name] = await self.create_application_emoji(
                    name=name, image=path.read_bytes()
                )
            except discord.HTTPException as error:
                log.warning("Could not upload the emoji %s: %s", name, error)
            else:
                log.info("Uploaded the emoji %s", name)

    async def _connect_database(self) -> None:
        """Connect to the database, waiting for as long as it cannot be reached.

        Starting during an outage would otherwise end the process. Any other
        failure, such as a refused login, is raised.
        """
        while True:
            try:
                await self.db.connect()
                return
            except pymysql.err.OperationalError as error:
                if not unreachable(error):
                    raise
                log.warning("Waiting for the database: %s", error)
                await asyncio.sleep(STARTUP_RETRY.total_seconds())

    def _gate_presses(self) -> None:
        """Hold back a member pressing Wisp's buttons too fast, before any runs.

        discord.py offers no hook before a press reaches its button, so the
        view store's dispatch is wrapped here, once, for every button and
        select. A held-back press is answered quietly so Discord never says
        "This interaction failed", and the member is told to ease up at most
        once per `BUTTON_WINDOW`. Members with Manage Server are never held back.
        """
        store = self._connection._view_store
        dispatch = store.dispatch_view

        def gated(component_type: int, custom_id: str, interaction: Any) -> None:
            if self.press_allowed(interaction, custom_id):
                dispatch(component_type, custom_id, interaction)
                return
            task = asyncio.create_task(self._hold_back(interaction))
            self._held_back.add(task)
            task.add_done_callback(self._held_back.discard)

        store.dispatch_view = gated  # type: ignore[method-assign]

    def press_allowed(self, interaction: discord.Interaction, custom_id: str) -> bool:
        """Whether a press goes through (see `_gate_presses`)."""
        user = interaction.user
        if isinstance(user, discord.Member) and user.guild_permissions.manage_guild:
            return True
        return self.press_gate.allow(user.id, custom_id, discord.utils.utcnow())

    async def _hold_back(self, interaction: discord.Interaction) -> None:
        """Answer a held-back press without running it; never raises."""
        try:
            if self.press_gate.nudge_due(interaction.user.id, discord.utils.utcnow()):
                await interaction.response.send_message(BUTTON_NUDGE, ephemeral=True)
            else:
                await interaction.response.defer()
        except discord.DiscordException:
            log.debug("Could not answer a held-back press", exc_info=True)

    async def limits(self, guild_id: int) -> Limits:
        """The guild's limits: staff's changes, else the defaults."""
        return limits_from_json((await self.settings.get(guild_id)).limits_json)

    async def _open_memory(self) -> None:
        """Open his long memory; if it cannot open, he talks on without it.

        The store is imported here so a broken ChromaDB install cannot stop
        Wisp from starting. A failure is logged now and posted once ready.
        """
        if config.GOOGLE_API_KEY is None:
            log.warning("Long memory is off: there is no Google key")
            return
        try:
            from db.memories import MemoryStore

            store = MemoryStore(config.MEMORY_PATH)
            await store.open()
            found = await store.count()
        except (ImportError, OSError, MemoryStoreError) as error:
            context = "opening WiSP's long memory"
            log.error("Error in %s", context, exc_info=error)
            self._startup_reports.append((context, _report_line(context, error)))
            return
        self.memory = store
        log.info("Long memory ready with %d memories", found)

    async def on_ready(self) -> None:
        """Post the errors from startup in every Wisp's House, the first time only."""
        reports, self._startup_reports = self._startup_reports, []
        for context, line in reports:
            await self._post_everywhere(context, line)

    async def on_message(self, message: discord.Message) -> None:
        """Ignore direct messages; run the staff commands in guild messages.

        Bare `!wisp` from staff opens the help menu. Guild messages also reach
        the cogs' own listeners.
        """
        if message.guild is None:
            return
        if is_bare_prefix(message.content):
            if await is_known_staff(self, message.author):
                await self._show_staff_menu(message)
            return
        await self.process_commands(message)

    async def _show_staff_menu(self, message: discord.Message) -> None:
        """Post the help menu where bare `!wisp` was typed; a failure is reported."""
        try:
            await reply(await self.get_context(message), staff_menu(self))
        except discord.HTTPException as error:
            await self.report_error(
                message.guild, "showing the staff menu", error, where=message.channel
            )

    async def on_command_error(
        self, context: commands.Context[Any], exception: commands.CommandError, /
    ) -> None:
        """Answer a staff command that could not run.

        A failed staff check, and an unknown command from anyone but staff, get
        no answer at all. An unknown command from staff gets the help menu, a
        channel Wisp can't see is named, other wrong arguments get the usage
        line, and anything else is reported where the command was used.
        """
        if isinstance(exception, commands.CheckFailure):
            return
        if isinstance(exception, commands.CommandNotFound):
            if await is_known_staff(self, context.author):
                await reply(context, staff_menu(self))
            return
        unseen = unseen_channel(context.guild, exception)
        if unseen is not None:
            await reply(context, cannot_see_line(unseen))
            return
        if isinstance(exception, commands.UserInputError) and context.command:
            await reply(context, usage_line(context.command))
            return
        cause = (
            exception.original
            if isinstance(exception, commands.CommandInvokeError)
            else exception
        )
        await self.report_error(
            context.guild, command_context(context), cause, where=context.channel
        )

    async def on_error(self, event_method: str, /, *args: Any, **kwargs: Any) -> None:
        """Report an exception raised in an event listener.

        The guild comes from the event's first argument when it has one. When
        that argument is a message, the error is posted in its channel.
        """
        error = sys.exc_info()[1]
        assert error is not None
        first = args[0] if args else None
        guild = getattr(first, "guild", None)
        await self.report_error(
            guild if isinstance(guild, discord.Guild) else None,
            event_method,
            error,
            where=first.channel if isinstance(first, discord.Message) else None,
        )

    async def close(self) -> None:
        """Shut the client down, then close the HTTP sessions and the database pool.

        A failure in one step never skips the later ones.
        """
        try:
            await super().close()
        finally:
            try:
                await self.ai.close()
            finally:
                try:
                    await self.songs.close()
                finally:
                    try:
                        await self.vision.close()
                    finally:
                        try:
                            await self.images.close()
                        finally:
                            try:
                                await self.share_links.close()
                            finally:
                                try:
                                    await self.embedder.close()
                                finally:
                                    try:
                                        if self.memory is not None:
                                            await self.memory.close()
                                    finally:
                                        await self.db.close()

    def app_emoji(self, name: str) -> discord.Emoji | None:
        """Return an application emoji, or None if it has not been uploaded."""
        found = self.emojis_by_name.get(name)
        if found is None and name not in self._missing_emojis:
            self._missing_emojis.add(name)
            log.warning("Application emoji %r has not been uploaded", name)
        return found

    def emoji(self, name: str) -> str:
        """Return an application emoji's text, or "" if it has not been uploaded."""
        found = self.app_emoji(name)
        return "" if found is None else str(found)

    def guild_lock(self, guild_id: int) -> asyncio.Lock:
        """Return the lock that serialises life updates for one guild."""
        return self._guild_locks.setdefault(guild_id, asyncio.Lock())

    def drawing_lock(self, guild_id: int) -> asyncio.Lock:
        """Return the lock that lets one drawing at a time be made for a guild.

        It is not the guild lock: a drawing waits for the image worker, and
        feeding must not wait for it.
        """
        return self._drawing_locks.setdefault(guild_id, asyncio.Lock())

    async def house_channel(
        self, guild: discord.Guild | None
    ) -> discord.abc.Messageable | None:
        """Return the guild's Wisp's House channel, or None if it cannot be used.

        A channel that is set but cannot be seen is logged.
        """
        if guild is None:
            return None
        channel_id = (await self.settings.get(guild.id)).house_channel_id
        if channel_id is None:
            return None
        channel = guild.get_channel_or_thread(channel_id)
        if isinstance(channel, discord.abc.Messageable):
            return channel
        log.error("WiSP's House %d is not available", channel_id)
        return None

    async def report_error(
        self,
        guild: discord.Guild | None,
        context: str,
        error: BaseException,
        *,
        where: discord.abc.Messageable | None = None,
    ) -> None:
        """Log an error and post it as plain text where it happened.

        `where` is the channel or thread the error happened in. Without one, or
        when it is in the track drop, the error goes to Wisp's House. This
        never raises: a failure to report is only logged.
        """
        log.error("Error in %s", context, exc_info=error)
        await self._post_report(guild, context, _report_line(context, error), where)

    async def report_error_everywhere(self, context: str, error: BaseException) -> None:
        """Log an error that belongs to no one guild and post it to every guild.

        This never raises: a failure to report is only logged.
        """
        log.error("Error in %s", context, exc_info=error)
        await self._post_everywhere(context, _report_line(context, error))

    async def _post_everywhere(self, context: str, line: str) -> None:
        """Post a report in Wisp's House of every guild Wisp is set up in.

        When the guilds cannot be listed for any reason, such as a closed or
        unconnected pool, the guilds the bot can see are used, so the report
        always goes out and the caller never sees an exception.
        """
        try:
            guilds = [
                guild
                for guild_id in await self.settings.guilds()
                if (guild := self.get_guild(guild_id)) is not None
            ]
        except Exception:
            log.exception("Could not list WiSP's guilds to report %s", context)
            guilds = list(self.guilds)
        for guild in guilds:
            await self._post_report(guild, context, line)

    async def _post_report(
        self,
        guild: discord.Guild | None,
        context: str,
        line: str,
        where: discord.abc.Messageable | None = None,
    ) -> None:
        """Post a report in `where`, else in Wisp's House.

        Where Wisp may not post (see `may_post_in`), the error goes to the House.
        When posting in `where` fails, through Discord or the network, the House
        is tried once. Without a guild the report is only logged.
        """
        if guild is None:
            return
        try:
            tracks_id = (await self.settings.get(guild.id)).tracks_channel_id
            if where is not None and may_post_in(where, tracks_id):
                try:
                    await where.send(line, allowed_mentions=_NO_PING)
                    return
                except (discord.DiscordException, aiohttp.ClientError, OSError):
                    log.exception("Could not post error report for %s", context)
            house = await self.house_channel(guild)
            if house is not None and house is not where:
                await house.send(line, allowed_mentions=_NO_PING)
        except Exception:
            log.exception("Could not post error report for %s", context)


def _report_line(context: str, error: BaseException) -> str:
    """The plain error report, cut to one message by `text_length`."""
    return clip(f"Error in {context}: {type(error).__name__}: {error}", MESSAGE_LIMIT)


# ---
# Startup
# ---


def main() -> None:
    """Configure logging and run the bot until it is stopped."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    WispBot().run(config.TOKEN, log_handler=None)


if __name__ == "__main__":
    main()
