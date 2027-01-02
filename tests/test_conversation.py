"""Tests for Wisp talking in his House: answers, fallbacks, cooldowns, chiming in.

Discord objects and the AI voice are fakes; the repositories are the real ones.
"""

import logging
import random
import re
from collections.abc import Awaitable, Callable, Iterator, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock

import discord
import pymysql
import pytest

import app
from ai.chain import AllProvidersFailed, ProviderError
from ai.prompt import Prompt
from cogs import assets, conversation
from cogs.assets import MoodGif
from cogs.conversation import Conversation, PokeButton
from cogs.pictures import sick_talk_image, talk_image, talk_mood
from cogs.speech import JOIN_ID, dances, expressions
from db.activity import ActivityRepo
from db.database import Database
from db.gifts import GiftRepo
from db.lives import LifeRepo
from db.lunchbox import WispLunchboxRepo
from db.memories import MemoryStore
from db.moody import MoodyRepo
from db.notes import NoteRepo
from db.players import PlayerRepo
from db.settings import SettingsRepo
from db.story import LifeStoryRepo
from wisp.bond import PickleStance
from wisp.chores import (
    is_napping,
    is_open,
    is_woken,
    open_mess,
    open_tantrum,
    start_nap,
    wake,
)
from wisp.disclaimer import DISCLAIMER
from wisp.life import Life, Mood, Phase, new_egg
from wisp.limits import (
    SLOW_LINES,
    TIRED_EGG_LINES,
    TIRED_LINES,
    Limits,
    limits_to_json,
)
from wisp.lines import LINES, Moment
from wisp.links import Track, TrackKind
from wisp.rules import (
    CHAT_POINTS,
    CHIME_IN_CHANCE,
    CHIME_IN_GAP,
    COLD_PICTURES,
    CONTEXT_LINE_CHARS,
    CONTEXT_LINES,
    CRANKY_FOR,
    FADING_BELOW,
    HANGRY_BELOW,
    LONELY_BELOW,
    MEMORY_RECENT_SKIP,
    MOOD_TALK_PICTURE_CHANCE,
    POKE_CREDITS_PER_DAY,
    POKE_FED_UP_AT,
    POKE_MAD_AT,
    POKE_SLEEP_AFTER,
    POKE_STREAK_GAP,
    POX_PICTURES,
    SICK_TALK_PICTURE_CHANCE,
    TALK_COOLDOWN,
    TV_SHOWS,
    WAIT_REACTION,
    WANTED_GIFT,
    WELLBEING_PER_POKE,
    WOKEN_FOR,
    Chore,
    Stage,
)
from wisp.story import Entry, EntryKind
from wisp.text import count
from wisp.voice import STAGE_FACES, PokeFlavor

GUILD_ID = 100
HOUSE_ID = 20
OTHER_CHANNEL_ID = 21
HOUSE_THREAD_ID = 22
STUDIO_ID = 23
JAM_THREAD_ID = 24
TRACKS_ID = 25
GENERAL_CHAT_ID = 26
WISP_ID = 999
NAP_POST_ID = 7000
WISP_ROLE_ID = 998
QUALIFYING_ROLE = 997
FIRST = 1
SECOND = 2
START = datetime(2026, 10, 23, 12, 0, tzinfo=UTC)
NO_PING = discord.AllowedMentions.none().to_dict()
PING_FIRST = {"parse": [], "users": [FIRST]}
OUTAGE = AllProvidersFailed([("gemini", "timed out"), ("groq", "HTTP 503")])

# ---
# Fakes
# ---


def make_channel(channel_id: int) -> MagicMock:
    channel = MagicMock(spec=discord.TextChannel)
    channel.id = channel_id
    channel.send = AsyncMock()
    return channel


def make_user(user_id: int, name: str, *, bot: bool = False) -> MagicMock:
    user = MagicMock(spec=discord.Member)
    user.id = user_id
    user.display_name = name
    user.bot = bot
    user.roles = [MagicMock(spec=discord.Role, id=QUALIFYING_ROLE)]
    return user


THIRD = 3
WISP = make_user(WISP_ID, "WiSP", bot=True)
MEMBERS = {
    FIRST: make_user(FIRST, "Member1"),
    SECOND: make_user(SECOND, "Member2"),
    THIRD: make_user(THIRD, "Member3"),
}
YOUNG = [
    (Phase.EGG, Stage.EGG, Moment.EGG_POKE),
    (Phase.HATCHING, Stage.EGG, Moment.EGG_POKE),
    (Phase.ALIVE, Stage.BABY, Moment.BABY_TALK),
]


class FakeServer:
    """A guild with Wisp's House, a track drop and a general chat."""

    def __init__(self) -> None:
        self.house = make_channel(HOUSE_ID)
        self.nap_post = MagicMock(spec=discord.Message)
        self.nap_post.edit = AsyncMock()
        self.house.fetch_message = AsyncMock(return_value=self.nap_post)
        tracks = make_channel(TRACKS_ID)
        tracks.name = "⏩｜track-drop"
        tracks.mention = f"<#{TRACKS_ID}>"
        general = make_channel(GENERAL_CHAT_ID)
        general.name = "⏪｜general-chat"
        self.guild = MagicMock(spec=discord.Guild)
        self.guild.id = GUILD_ID
        self.wisp_role = MagicMock(spec=discord.Role)
        self.wisp_role.id = WISP_ROLE_ID
        self.guild.self_role = self.wisp_role
        self.guild.get_channel_or_thread.side_effect = {HOUSE_ID: self.house}.get
        self.guild.get_channel.side_effect = {
            TRACKS_ID: tracks,
            GENERAL_CHAT_ID: general,
        }.get


class MessageFactory:
    """Builds fake messages in the fake guild, in Wisp's House by default."""

    def __init__(self, server: FakeServer) -> None:
        self._server = server
        self._next_id = 5000

    def __call__(
        self,
        content: str,
        *,
        author: MagicMock = MEMBERS[FIRST],
        channel: MagicMock | None = None,
        mentions: Sequence[MagicMock] = (),
        role_mentions: Sequence[MagicMock] = (),
        replying_to: MagicMock | None = None,
    ) -> MagicMock:
        self._next_id += 1
        message = MagicMock(spec=discord.Message)
        message.id = self._next_id
        message.guild = self._server.guild
        message.author = author
        message.channel = self._server.house if channel is None else channel
        message.content = content
        message.mentions = list(mentions)
        message.role_mentions = list(role_mentions)
        message.reference = None
        if replying_to is not None:
            message.reference = MagicMock(spec=discord.MessageReference)
            message.reference.resolved = replying_to
        message.reply = AsyncMock()
        message.add_reaction = AsyncMock()
        message.attachments = []
        message.stickers = []
        message.embeds = []
        return message

    def to_wisp(self, text: str, author: MagicMock = MEMBERS[FIRST]) -> MagicMock:
        return self(f"<@{WISP_ID}> {text}", author=author, mentions=[WISP])


class FixedRandom(random.Random):
    """A random source whose every roll is the same number."""

    def __init__(self, roll: float) -> None:
        super().__init__()
        self.roll = roll

    def random(self) -> float:
        return self.roll


class Clock:
    """The time Wisp sees, moved forward by the tests."""

    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        return self.now

    def advance(self, delta: timedelta) -> None:
        self.now += delta


@pytest.fixture
def server() -> FakeServer:
    return FakeServer()


@pytest.fixture
def ai(bot: app.WispBot, monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    """Wisp's AI voice; each test sets what it answers or raises."""
    complete = AsyncMock(return_value="hey you")
    monkeypatch.setattr(bot.ai, "complete", complete)
    return complete


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    fake = Clock()
    monkeypatch.setattr(discord.utils, "utcnow", fake)
    return fake


@pytest.fixture
def bot(
    db: Database, server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> Iterator[app.WispBot]:
    wisp_bot = app.WispBot()
    wisp_bot.settings = SettingsRepo(db)
    wisp_bot.lives = LifeRepo(db)
    wisp_bot.story = LifeStoryRepo(db)
    wisp_bot.gifts = GiftRepo(db)
    wisp_bot.players = PlayerRepo(db)
    wisp_bot.activity_log = ActivityRepo(db)
    wisp_bot.notes = NoteRepo(db)
    wisp_bot.wisp_lunchbox = WispLunchboxRepo(db)
    wisp_bot.moody = MoodyRepo(db)
    monkeypatch.setattr(app.WispBot, "user", WISP)
    monkeypatch.setattr(wisp_bot, "get_guild", lambda _id: server.guild)
    yield wisp_bot


@pytest.fixture
def cog(bot: app.WispBot, ai: AsyncMock, clock: Clock) -> Conversation:
    """The conversation cog, with rolls that never chime in."""
    conversation = Conversation(bot)
    conversation.rng = FixedRandom(1.0)
    return conversation


@pytest.fixture
def message(server: FakeServer) -> MessageFactory:
    return MessageFactory(server)


@pytest.fixture(autouse=True)
async def configured(bot: app.WispBot) -> None:
    """Wisp's House is set, and the members have already seen the disclaimer."""
    await bot.settings.update(GUILD_ID, house_channel_id=HOUSE_ID)
    for member in (FIRST, SECOND):
        await bot.players.see_disclaimer(GUILD_ID, member, START)


async def lay(
    bot: app.WispBot,
    stage: Stage = Stage.ADULT,
    phase: Phase = Phase.ALIVE,
    health: float = 80.0,
) -> Life:
    life = new_egg(1, START - timedelta(days=20))
    life.phase = phase
    life.health = health
    if phase not in (Phase.EGG, Phase.HATCHING):
        life.stage = life.peak_stage = stage
        life.hatched_at = life.stage_started_at = START - timedelta(days=19)
    return await bot.lives.insert(GUILD_ID, life)


async def lay_napping(bot: app.WispBot, stage: Stage = Stage.ADULT) -> Life:
    """A living Wisp asleep with the lights still on, shown by the post NAP_POST_ID."""
    life = await lay(bot, stage)
    start_nap(life)
    life.nap_message_id = NAP_POST_ID
    await bot.lives.save(GUILD_ID, life)
    return life


async def enroll(bot: app.WispBot, *user_ids: int) -> None:
    """Let members feed Wisp: the qualifying role is set and they opened the board."""
    await bot.settings.add_role(GUILD_ID, QUALIFYING_ROLE)
    for user_id in user_ids:
        await bot.players.activate(GUILD_ID, user_id, START)


async def points(bot: app.WispBot, user_id: int) -> int:
    return (await bot.players.get(GUILD_ID, user_id)).balance


def give_emojis(bot: app.WispBot, *names: str) -> None:
    bot.emojis_by_name = {
        name: cast(discord.Emoji, discord.PartialEmoji(name=name, id=index))
        for index, name in enumerate(names, start=1)
    }


def prompts(ai: AsyncMock) -> list[Prompt]:
    return [call.args[0] for call in ai.await_args_list]


def reply_text(message: MagicMock) -> str:
    """The one reply to `message`, checked to ping nobody."""
    message.reply.assert_awaited_once()
    kwargs = message.reply.await_args.kwargs
    assert kwargs["mention_author"] is False
    assert kwargs["allowed_mentions"].to_dict() == NO_PING
    (text,) = message.reply.await_args.args
    return str(text)


def is_line(text: str, moment: Moment) -> bool:
    return any(text in LINES[(moment, feeling)] for feeling in Mood)


def reports(server: FakeServer) -> list[str]:
    """The error lines posted in Wisp's House."""
    lines = [str(call.args[0]) for call in server.house.send.await_args_list]
    return [line for line in lines if line.startswith("Error in ")]


# ---
# Who Wisp answers
# ---


async def test_first_talk_shows_the_disclaimer_once_before_the_answer(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    clock: Clock,
) -> None:
    await lay(bot)
    first = message.to_wisp("hi", author=MEMBERS[THIRD])

    await cog.on_message(first)

    texts = [call.args[0] for call in first.reply.await_args_list]
    assert texts == [DISCLAIMER, "hey you"]
    for call in first.reply.await_args_list:
        assert call.kwargs["allowed_mentions"].to_dict() == NO_PING
    assert (await bot.players.get(GUILD_ID, THIRD)).disclaimer_seen_at == START
    clock.now += timedelta(minutes=1)
    again = message.to_wisp("hi again", author=MEMBERS[THIRD])
    await cog.on_message(again)
    assert reply_text(again) == "hey you"


@pytest.mark.parametrize("joined", [False, True])
async def test_the_first_talk_offers_the_join_button_until_joined(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    joined: bool,
) -> None:
    await lay(bot)
    await bot.settings.add_role(GUILD_ID, QUALIFYING_ROLE)
    if joined:
        await bot.players.activate(GUILD_ID, THIRD, START)
    first = message.to_wisp("hi", author=MEMBERS[THIRD])

    await cog.on_message(first)

    note = first.reply.await_args_list[0]
    view = note.kwargs.get("view")
    offered = [] if view is None else [child.custom_id for child in view.children]
    assert offered == ([] if joined else [JOIN_ID])
    assert ("press Join WiSP" in note.args[0]) is not joined


async def test_mention_gets_an_ai_reply_without_pings(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
) -> None:
    await lay(bot)
    give_emojis(bot, "wisp_happy", "wisp_coin", "snack_cheese")
    ai.return_value = "hey you :wisp_happy:"
    said = message.to_wisp("hi there")

    await cog.on_message(said)

    assert reply_text(said) == "hey you <:wisp_happy:1>"
    (prompt,) = prompts(ai)
    assert prompt.user.endswith("Member1 says to you: hi there")
    assert ":wisp_happy:" in prompt.system
    assert "wisp_coin" not in prompt.system
    assert "snack_cheese" not in prompt.system
    server.house.typing.assert_called_once_with()
    server.house.send.assert_not_awaited()
    assert (await bot.players.get(GUILD_ID, FIRST)).bond == 0
    assert (
        await bot.activity_log.people_since(GUILD_ID, START - timedelta(days=30)) == 0
    )


async def test_expressions_in_replies_are_counted(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    clock: Clock,
) -> None:
    await lay(bot)
    give_emojis(bot, "wisp_happy", "wisp_wink")
    ai.return_value = ":wisp_wink: hey :wisp_gone: :wisp_wink:"

    await cog.on_message(message.to_wisp("hi"))
    ai.return_value = "ok :wisp_happy:"
    clock.advance(TALK_COOLDOWN)
    await cog.on_message(message.to_wisp("again"))

    assert await bot.wisp_lunchbox.favorite_expressions(GUILD_ID) == [
        "wisp_wink",
        "wisp_happy",
    ]


async def test_expressions_in_chime_ins_are_counted(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay(bot)
    give_emojis(bot, "wisp_happy")
    ai.return_value = "y'all are cooking :wisp_happy:"
    cog.rng = FixedRandom(0.0)

    await cog.on_message(message("this mix is wild"))

    assert await bot.wisp_lunchbox.favorite_expressions(GUILD_ID) == ["wisp_happy"]


@pytest.mark.parametrize("stage", [Stage.BABY, Stage.ADULT])
async def test_canned_lines_count_no_expressions(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    stage: Stage,
) -> None:
    await lay(bot, stage)
    give_emojis(bot, "wisp_happy")
    ai.side_effect = OUTAGE
    said = message.to_wisp("hi")

    await cog.on_message(said)

    said.reply.assert_awaited_once()
    assert await bot.wisp_lunchbox.favorite_expressions(GUILD_ID) == []


async def test_reply_to_wisp_counts_as_talking_to_him(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay(bot)
    wisp_line = MagicMock(spec=discord.Message)
    wisp_line.author = WISP
    member_line = MagicMock(spec=discord.Message)
    member_line.author = MEMBERS[FIRST]
    to_wisp = message("what do you mean", replying_to=wisp_line)
    to_member = message("lol same", author=MEMBERS[SECOND], replying_to=member_line)

    await cog.on_message(to_wisp)
    await cog.on_message(to_member)

    assert reply_text(to_wisp) == "hey you"
    assert prompts(ai)[0].user.endswith("Member1 says to you: what do you mean")
    to_member.reply.assert_not_awaited()
    assert ai.await_count == 1


async def test_mentioning_wisps_role_counts_as_talking_to_him(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
) -> None:
    await lay(bot)
    said = message(f"<@&{WISP_ROLE_ID}> hi there", role_mentions=[server.wisp_role])

    await cog.on_message(said)

    assert reply_text(said) == "hey you"
    assert prompts(ai)[0].user.endswith("Member1 says to you: hi there")


async def test_messages_outside_the_house_are_ignored(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay(bot)
    house_thread = MagicMock(spec=discord.Thread)
    house_thread.id = HOUSE_THREAD_ID
    house_thread.parent_id = HOUSE_ID
    elsewhere = message(
        f"<@{WISP_ID}> elsewhere",
        channel=make_channel(OTHER_CHANNEL_ID),
        mentions=[WISP],
    )
    in_thread = message(
        f"<@{WISP_ID}> in a duel thread", channel=house_thread, mentions=[WISP]
    )

    await cog.on_message(elsewhere)
    await cog.on_message(in_thread)

    ai.assert_not_awaited()
    elsewhere.reply.assert_not_awaited()
    in_thread.reply.assert_not_awaited()

    await cog.on_message(message.to_wisp("you there?"))

    (prompt,) = prompts(ai)
    assert "elsewhere" not in prompt.user
    assert "duel thread" not in prompt.user


async def test_wisp_stays_quiet_in_a_studio_post(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay(bot)
    await bot.settings.update(
        GUILD_ID, studio_forum_id=STUDIO_ID, jam_thread_id=JAM_THREAD_ID
    )
    jam = MagicMock(spec=discord.Thread)
    jam.id = JAM_THREAD_ID
    jam.parent_id = STUDIO_ID
    jam.send = AsyncMock()
    cog.rng = FixedRandom(0.0)
    asked = message(f"<@{WISP_ID}> how do I feed you?", channel=jam, mentions=[WISP])
    chatter = message("how does WiSP grow up?", channel=jam)

    await cog.on_message(asked)
    await cog.on_message(chatter)

    ai.assert_not_awaited()
    asked.reply.assert_not_awaited()
    chatter.reply.assert_not_awaited()
    jam.send.assert_not_awaited()

    await cog.on_message(message.to_wisp("you there?"))

    (prompt,) = prompts(ai)
    assert "feed you" not in prompt.user
    assert "grow up" not in prompt.user


@pytest.mark.parametrize(("phase", "stage", "moment"), YOUNG)
async def test_egg_and_baby_answer_through_the_ai(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
    phase: Phase,
    stage: Stage,
    moment: Moment,
) -> None:
    await lay(bot, stage, phase)
    ai.return_value = "*the shell wobbles toward you*"
    said = message.to_wisp("hello little one")

    await cog.on_message(said)

    assert reply_text(said) == "*the shell wobbles toward you*"
    (prompt,) = prompts(ai)
    if stage is Stage.EGG:
        assert prompt.user.endswith("Member1 pokes the egg and says: hello little one")
    else:
        assert "You're a Baby" in prompt.system
        assert prompt.user.endswith("Member1 says to you: hello little one")
    server.house.typing.assert_called_once_with()


@pytest.mark.parametrize(("phase", "stage", "moment"), YOUNG)
async def test_egg_and_baby_fall_back_to_their_own_lines(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
    phase: Phase,
    stage: Stage,
    moment: Moment,
) -> None:
    await lay(bot, stage, phase)
    ai.side_effect = OUTAGE
    said = message.to_wisp("hello little one")

    await cog.on_message(said)

    assert is_line(reply_text(said), moment)
    (report,) = reports(server)
    assert report.startswith("Error in WiSP's AI voice: AllProvidersFailed")


@pytest.mark.parametrize(("phase", "stage", "moment"), YOUNG)
async def test_egg_and_baby_fall_back_when_no_words_are_left(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    phase: Phase,
    stage: Stage,
    moment: Moment,
) -> None:
    await lay(bot, stage, phase)
    ai.return_value = "<pickles>love</pickles>"
    said = message.to_wisp("poke")

    await cog.on_message(said)

    assert is_line(reply_text(said), moment)


async def test_egg_knows_who_has_been_feeding_it(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
) -> None:
    life = await lay(bot, Stage.EGG, Phase.EGG)
    assert life.id is not None
    for index, (user_id, points) in enumerate(((FIRST, 5), (SECOND, 1))):
        track = Track(TrackKind.SUNO, f"suno:{index}", f"https://suno.test/{index}")
        await bot.activity_log.record_feed(
            GUILD_ID, life.id, user_id, track, points, index, START
        )

    for user_id in (FIRST, SECOND, THIRD):
        await cog.on_message(message.to_wisp("hi egg", author=MEMBERS[user_id]))

    top, some, none = (prompt.system for prompt in prompts(ai))
    assert "Member1's songs have fed it more than anyone's." in top
    assert "Member2's songs have been feeding it." in some
    assert "Member3 hasn't fed it any songs yet." in none


async def test_egg_posts_its_own_emoji_and_keeps_nothing(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
) -> None:
    await lay(bot, Stage.EGG, Phase.EGG)
    give_emojis(bot, "wisp_egg", "wisp_happy")
    ai.return_value = "*wobble* :wisp_egg: <pickles>love</pickles><note>eggs</note>"
    said = message.to_wisp("I love pickles")

    await cog.on_message(said)

    assert reply_text(said) == "*wobble* <:wisp_egg:1>"
    (prompt,) = prompts(ai)
    assert ":wisp_egg:" in prompt.system
    assert ":wisp_happy:" not in prompt.system
    assert await bot.wisp_lunchbox.favorite_expressions(GUILD_ID) == []
    assert (await bot.players.get(GUILD_ID, FIRST)).pickle_stance is None
    assert await bot.notes.recent(GUILD_ID, FIRST) == []


async def test_egg_without_its_emoji_uploaded_is_not_offered_one(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay(bot, Stage.EGG, Phase.EGG)
    give_emojis(bot, "wisp_happy")

    await cog.on_message(message.to_wisp("hi"))

    (prompt,) = prompts(ai)
    assert "wisp_egg" not in prompt.system


async def test_baby_saves_a_pickle_stance_but_no_note(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
) -> None:
    await lay(bot, Stage.BABY)
    give_emojis(bot, "wisp_happy", "wisp_egg")
    ai.return_value = "ew! :wisp_happy: <pickles>love</pickles><note>pickles</note>"
    said = message.to_wisp("I love pickles")

    await cog.on_message(said)

    assert reply_text(said) == "ew! <:wisp_happy:1>"
    (prompt,) = prompts(ai)
    assert ":wisp_happy:" in prompt.system and "wisp_egg" not in prompt.system
    assert "<note>" not in prompt.system
    player = await bot.players.get(GUILD_ID, FIRST)
    assert player.pickle_stance is PickleStance.LOVE
    assert await bot.notes.recent(GUILD_ID, FIRST) == []
    assert await bot.wisp_lunchbox.favorite_expressions(GUILD_ID) == ["wisp_happy"]


@pytest.mark.parametrize("phase", [None, Phase.DEAD])
async def test_no_life_means_silence(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    phase: Phase | None,
) -> None:
    if phase is not None:
        await lay(bot, Stage.ADULT, phase)
    said = message.to_wisp("anyone home?")

    await cog.on_message(said)

    said.reply.assert_not_awaited()
    ai.assert_not_awaited()


async def test_banned_member_is_ignored(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
) -> None:
    await lay(bot)
    await bot.players.set_offense(GUILD_ID, FIRST, 1, START + timedelta(days=1), False)
    cog.rng = FixedRandom(0.0)
    said = message.to_wisp("hey wisp")

    await cog.on_message(said)
    await cog.on_message(message("just chatting"))

    said.reply.assert_not_awaited()
    server.house.send.assert_not_awaited()
    ai.assert_not_awaited()


async def test_bots_are_never_answered(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay(bot)
    other_bot = make_user(SECOND, "Helper", bot=True)
    said = message.to_wisp("beep", author=other_bot)

    await cog.on_message(said)

    said.reply.assert_not_awaited()
    ai.assert_not_awaited()


# ---
# Cooldowns and outages
# ---


async def test_cooldown_stops_mention_spam(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    clock: Clock,
) -> None:
    await lay(bot)
    spam = [message.to_wisp(f"hey {index}") for index in range(3)]

    for gap, said in zip((0, 1, 2), spam):
        clock.advance(timedelta(seconds=gap))
        await cog.on_message(said)

    assert ai.await_count == 1
    assert reply_text(spam[0]) == "hey you"
    spam[1].reply.assert_not_awaited()
    spam[2].reply.assert_not_awaited()
    spam[0].add_reaction.assert_not_awaited()
    spam[1].add_reaction.assert_awaited_once_with(WAIT_REACTION)
    spam[2].add_reaction.assert_awaited_once_with(WAIT_REACTION)

    someone_else = message.to_wisp("my turn", author=MEMBERS[SECOND])
    await cog.on_message(someone_else)
    assert reply_text(someone_else) == "hey you"

    clock.advance(TALK_COOLDOWN - timedelta(seconds=3))
    later = message.to_wisp("ok now?")
    await cog.on_message(later)
    assert reply_text(later) == "hey you"
    assert ai.await_count == 3


async def test_cooldown_applies_to_the_egg_too(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    clock: Clock,
) -> None:
    await lay(bot, Stage.EGG, Phase.EGG)
    first = message.to_wisp("poke")
    second = message.to_wisp("poke again")

    await cog.on_message(first)
    clock.advance(TALK_COOLDOWN - timedelta(seconds=1))
    await cog.on_message(second)

    assert reply_text(first) == "hey you"
    second.reply.assert_not_awaited()
    assert ai.await_count == 1


async def test_ai_outage_falls_back_and_reports_once(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
    clock: Clock,
) -> None:
    await lay(bot)
    ai.side_effect = OUTAGE

    first = message.to_wisp("hello?")
    await cog.on_message(first)
    clock.advance(TALK_COOLDOWN)
    second = message.to_wisp("hello??")
    await cog.on_message(second)

    assert is_line(reply_text(first), Moment.CHAT_FALLBACK)
    assert is_line(reply_text(second), Moment.CHAT_FALLBACK)
    assert reports(server) == [
        "Error in WiSP's AI voice: AllProvidersFailed: "
        "gemini: timed out; groq: HTTP 503"
    ]

    ai.side_effect = None
    ai.return_value = "back online"
    clock.advance(TALK_COOLDOWN)
    third = message.to_wisp("you ok?")
    await cog.on_message(third)
    assert reply_text(third) == "back online"

    ai.side_effect = OUTAGE
    clock.advance(TALK_COOLDOWN)
    await cog.on_message(message.to_wisp("and now?"))
    assert len(reports(server)) == 2


async def test_reply_with_no_words_left_falls_back(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
) -> None:
    await lay(bot)
    ai.return_value = "<note>plays bass</note>"
    said = message.to_wisp("hey")

    await cog.on_message(said)

    assert is_line(reply_text(said), Moment.CHAT_FALLBACK)
    assert await bot.notes.recent(GUILD_ID, FIRST) == []
    server.house.send.assert_not_awaited()


async def test_failed_reply_is_posted_in_the_house(
    cog: Conversation,
    bot: app.WispBot,
    message: MessageFactory,
    server: FakeServer,
) -> None:
    await lay(bot)
    said = message.to_wisp("hey")
    said.reply.side_effect = discord.Forbidden(
        MagicMock(status=403), "Missing Permissions"
    )

    await cog.on_message(said)

    (report,) = reports(server)
    assert report.startswith("Error in talking in WiSP's House: Forbidden")
    server.house.send.assert_awaited_once()
    assert server.house.send.await_args.kwargs["allowed_mentions"].to_dict() == (
        discord.AllowedMentions.none().to_dict()
    )


# ---
# What Wisp keeps
# ---


async def test_pickle_stance_from_a_reply_is_saved(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    clock: Clock,
) -> None:
    await lay(bot, Stage.TEEN)
    ai.return_value = "pickles? gross. <pickles>love</pickles>"
    said = message.to_wisp("I love pickles")

    await cog.on_message(said)

    assert reply_text(said) == "pickles? gross."
    player = await bot.players.get(GUILD_ID, FIRST)
    assert player.pickle_stance is PickleStance.LOVE

    clock.advance(TALK_COOLDOWN)
    await cog.on_message(message.to_wisp("so about pickles"))
    assert "Member1 loves pickles" in prompts(ai)[1].system


async def test_notes_saved_only_from_adult_on(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    clock: Clock,
) -> None:
    life = await lay(bot, Stage.TEEN)
    ai.return_value = "nice <note>plays bass</note>"
    teen_heard = message.to_wisp("I play bass")

    await cog.on_message(teen_heard)

    assert reply_text(teen_heard) == "nice"
    assert await bot.notes.recent(GUILD_ID, FIRST) == []

    life.stage = Stage.ADULT
    await bot.lives.save(GUILD_ID, life)
    clock.advance(TALK_COOLDOWN)
    await cog.on_message(message.to_wisp("I play bass"))
    assert await bot.notes.recent(GUILD_ID, FIRST) == ["plays bass"]

    clock.advance(TALK_COOLDOWN)
    await cog.on_message(message.to_wisp("guess what I play"))
    assert "- plays bass" in prompts(ai)[2].system


async def test_named_member_is_called_by_their_wisp_name(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay(bot)
    await bot.players.set_name(GUILD_ID, FIRST, "Aria")

    await cog.on_message(message.to_wisp("hi"))

    (prompt,) = prompts(ai)
    assert "you're talking to Aria." in prompt.system
    assert prompt.user.endswith("Aria says to you: hi")


# ---
# Chiming in
# ---


async def test_adult_chimes_in_rarely_and_not_back_to_back(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
    clock: Clock,
) -> None:
    await lay(bot)
    ai.return_value = (
        "y'all are cooking <note>likes mixes</note><pickles>hate</pickles>"
    )

    cog.rng = FixedRandom(CHIME_IN_CHANCE)
    await cog.on_message(message("warming up"))
    ai.assert_not_awaited()

    cog.rng = FixedRandom(0.0)
    first = message("this mix is wild")
    await cog.on_message(first)

    server.house.send.assert_awaited_once()
    assert server.house.send.await_args.args == ("y'all are cooking",)
    assert server.house.send.await_args.kwargs["allowed_mentions"].to_dict() == (
        NO_PING
    )
    first.reply.assert_not_awaited()
    (prompt,) = prompts(ai)
    assert "<note>" not in prompt.system
    assert "<pickles>" not in prompt.system
    assert "Member1: this mix is wild" in prompt.user
    assert await bot.notes.recent(GUILD_ID, FIRST) == []
    assert (await bot.players.get(GUILD_ID, FIRST)).pickle_stance is None

    clock.advance(CHIME_IN_GAP - timedelta(seconds=1))
    await cog.on_message(message("still going"))
    assert server.house.send.await_count == 1

    clock.advance(timedelta(seconds=1))
    await cog.on_message(message("one more"))
    assert server.house.send.await_count == 2


async def test_failed_chime_in_says_nothing_but_the_report(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
) -> None:
    await lay(bot)
    ai.side_effect = OUTAGE
    cog.rng = FixedRandom(0.0)

    await cog.on_message(message("anyone around"))

    server.house.send.assert_awaited_once()
    (report,) = reports(server)
    assert report.startswith("Error in WiSP's AI voice")


@pytest.mark.parametrize("stage", [Stage.BABY, Stage.CHILD, Stage.TEEN])
async def test_teen_never_chimes_in(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
    stage: Stage,
) -> None:
    await lay(bot, stage)
    cog.rng = FixedRandom(0.0)

    await cog.on_message(message("this mix is wild"))

    server.house.send.assert_not_awaited()
    ai.assert_not_awaited()


# ---
# Context
# ---


async def test_context_includes_recent_house_lines(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay(bot)
    long_line = "x" * (CONTEXT_LINE_CHARS + 100)
    await cog.on_message(message("first line"))
    await cog.on_message(
        message(
            f"hey <@{FIRST}> <@3>  look <@&5> at <#7>\nthis",
            author=MEMBERS[SECOND],
            mentions=[MEMBERS[FIRST]],
        )
    )
    await cog.on_message(message("my own line <:wisp_happy:1>", author=WISP))
    await cog.on_message(
        message(
            f"hi <@{WISP_ID}>  beep",
            author=make_user(3, "Helper", bot=True),
            mentions=[WISP],
        )
    )
    await cog.on_message(message(long_line, author=MEMBERS[SECOND]))
    await cog.on_message(
        message(
            f"<@!{WISP_ID}> thoughts on <@{SECOND}>?",
            mentions=[WISP, MEMBERS[SECOND]],
        )
    )

    (prompt,) = prompts(ai)
    chat = "\n".join(
        (
            "Member1: first line",
            "Member2: hey Member1 look at this",
            "WiSP: my own line :wisp_happy:",
            "Helper: hi beep",
            f"Member2: {'x' * CONTEXT_LINE_CHARS}",
        )
    )
    assert f"{chat}\n\n" in prompt.user
    assert prompt.user.count("thoughts on") == 1
    assert prompt.user.endswith("Member1 says to you: thoughts on Member2?")


async def test_context_reads_channel_links_as_their_names(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay(bot)
    await bot.settings.update(GUILD_ID, tracks_channel_id=TRACKS_ID)
    await cog.on_message(
        message(f"put it in <#{TRACKS_ID}> so i can munch!", author=WISP)
    )
    await cog.on_message(
        message(f"see you in <#{GENERAL_CHAT_ID}> and <#7>", author=MEMBERS[SECOND])
    )
    await cog.on_message(message.to_wisp("i gotchu"))

    (prompt,) = prompts(ai)
    assert "WiSP: put it in #track-drop so i can munch!\n" in prompt.user
    assert "Member2: see you in #general-chat and\n" in prompt.user


async def test_he_knows_how_many_tracks_the_speaker_fed_him_today(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    life = await lay(bot)
    assert life.id is not None
    for index, at in enumerate((START, START - timedelta(days=1))):
        track = Track(TrackKind.SUNO, f"suno:{index}", f"https://suno.test/{index}")
        await bot.activity_log.record_feed(
            GUILD_ID, life.id, FIRST, track, 1, index, at
        )

    await cog.on_message(message.to_wisp("sure i just did"))
    await cog.on_message(message.to_wisp("me too", author=MEMBERS[SECOND]))

    fed, unfed = (prompt.system for prompt in prompts(ai))
    assert "Member1 has fed you a track today" in fed
    assert "No track from Member2 has reached you today" in unfed


async def test_staff_commands_are_not_talk(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
) -> None:
    await lay(bot)
    cog.rng = FixedRandom(0.0)
    commands = [
        message("!wisp freeze"),
        message("!WISP Roles list", author=MEMBERS[SECOND]),
        message(f"!wisp <@{WISP_ID}> are you there", mentions=[WISP]),
        message("!WISP"),
        message(" !wisp ", author=MEMBERS[SECOND]),
    ]
    for command in commands:
        await cog.on_message(command)

    ai.assert_not_awaited()
    server.house.send.assert_not_awaited()
    for command in commands:
        command.reply.assert_not_awaited()

    cog.rng = FixedRandom(1.0)
    await cog.on_message(message("!wispy is a word", author=MEMBERS[SECOND]))
    await cog.on_message(message.to_wisp("you there?"))

    (prompt,) = prompts(ai)
    assert "Member2: !wispy is a word" in prompt.user
    assert "freeze" not in prompt.user
    assert "Roles" not in prompt.user
    assert "are you there" not in prompt.user


async def test_context_keeps_only_the_latest_lines(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay(bot)
    for index in range(CONTEXT_LINES + 2):
        await cog.on_message(message(f"line {index:02}", author=MEMBERS[SECOND]))

    await cog.on_message(message.to_wisp("you following?"))

    (prompt,) = prompts(ai)
    assert "line 01" not in prompt.user
    assert "line 02" in prompt.user
    assert f"line {CONTEXT_LINES + 1:02}" in prompt.user


def test_expressions_are_wisp_faces_without_the_coin_or_the_egg(
    bot: app.WispBot,
) -> None:
    give_emojis(
        bot,
        "wisp_sad",
        "snack_cheese",
        "wisp_coin",
        "wisp_coin_mini",
        "wisp_egg",
        "wisp_happy",
    )

    assert expressions(bot, Stage.TEEN) == ["wisp_happy", "wisp_sad"]


@pytest.mark.parametrize(
    ("stage", "gets_nap"),
    [
        (Stage.BABY, True),
        (Stage.CHILD, True),
        (Stage.TEEN, False),
        (Stage.ADULT, False),
        (Stage.ROCKSTAR, False),
        (Stage.OLD_FOGEY, False),
    ],
)
def test_the_nap_emoji_is_only_for_baby_and_child(
    bot: app.WispBot, stage: Stage, gets_nap: bool
) -> None:
    give_emojis(bot, "wisp_happy", "wisp_nap", "wisp_gg")

    assert ("wisp_nap" in expressions(bot, stage)) is gets_nap
    assert "wisp_happy" in expressions(bot, stage)


@pytest.mark.parametrize("stage", [Stage.BABY, Stage.CHILD])
def test_little_stages_use_only_their_own_faces_in_order(
    bot: app.WispBot, stage: Stage
) -> None:
    give_emojis(bot, "wisp_meh", "wisp_gg", "wisp_dead", "wisp_happy", "wisp_coin")

    faces = expressions(bot, stage)

    assert faces == [name for name in STAGE_FACES[stage] if name in faces]
    assert faces[:2] == ["wisp_happy", "wisp_meh"]
    assert "wisp_gg" not in faces and "wisp_coin" not in faces
    assert "wisp_dead" in faces


@pytest.mark.parametrize(
    "stage", [Stage.TEEN, Stage.ADULT, Stage.ROCKSTAR, Stage.OLD_FOGEY]
)
def test_grown_stages_use_only_myras_faces(bot: app.WispBot, stage: Stage) -> None:
    give_emojis(bot, "wisp_rofl", "wisp_gg", "wisp_drummer", "wisp_happy")

    assert expressions(bot, stage) == ["wisp_happy", "wisp_rofl"]


@pytest.mark.parametrize(
    ("stage", "drums"),
    [
        (Stage.BABY, False),
        (Stage.CHILD, False),
        (Stage.TEEN, False),
        (Stage.ADULT, False),
        (Stage.ROCKSTAR, True),
        (Stage.OLD_FOGEY, False),
    ],
)
def test_only_the_rockstar_gets_the_drummer(
    bot: app.WispBot, stage: Stage, drums: bool
) -> None:
    give_emojis(bot, "wisp_drummer", "wisp_slowdance", "wisp_rocks")

    moves = dances(bot, stage)

    assert ("wisp_drummer" in moves) is drums
    assert ("wisp_slowdance" in moves) is (stage not in (Stage.BABY, Stage.CHILD))
    assert ("wisp_rocks" in moves) is (stage in (Stage.ROCKSTAR, Stage.OLD_FOGEY))


# ---
# His own emojis
# ---


async def test_wisps_own_emojis_are_pointed_out_in_the_prompt(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay(bot)
    give_emojis(bot, "wisp_happy", "snack_cheese")
    said = message.to_wisp("look <:wisp_happy:1> <a:WispDance:77> <:pepe:5>")

    await cog.on_message(said)

    (prompt,) = prompts(ai)
    assert prompt.user.endswith(
        "Member1 says to you: look :wisp_happy: :WispDance: :pepe: "
        "(they used your own emojis: wisp_happy, which is your happy face; "
        "WispDance, which is a ViiBR emote of WiSP)"
    )


async def test_only_emoji_names_discord_allows_are_read(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay(bot)
    overlong = "wisp" + "x" * 30
    said = message.to_wisp(f"hi <:wïsp:1> <:{overlong}:2> <:wisp_say_everyone:3>")

    await cog.on_message(said)

    (prompt,) = prompts(ai)
    assert prompt.user.endswith(
        f"Member1 says to you: hi <:wïsp:1> <:{overlong}:2> :wisp_say_everyone: "
        "(they used your own emoji: wisp_say_everyone, which is a ViiBR emote of WiSP)"
    )


async def test_the_egg_sees_its_own_emoji_in_a_message(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay(bot, Stage.EGG, Phase.EGG)
    give_emojis(bot, "wisp_egg")

    await cog.on_message(message.to_wisp("is this you <:wisp_egg:1>"))

    (prompt,) = prompts(ai)
    assert prompt.user.endswith(
        "(they used WiSP's own emoji: wisp_egg, which is WiSP's egg face)"
    )


async def test_messages_without_his_emojis_get_no_note(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay(bot)
    give_emojis(bot, "wisp_happy")

    await cog.on_message(message.to_wisp("hi <:pepe:5>"))

    (prompt,) = prompts(ai)
    assert prompt.user.endswith("Member1 says to you: hi :pepe:")


# ---
# The Poke Wisp button
# ---


def make_interaction(
    server: FakeServer, bot: app.WispBot, user_id: int = FIRST
) -> MagicMock:
    interaction = MagicMock(spec=discord.Interaction)
    interaction.client = bot
    interaction.guild = server.guild
    interaction.guild_id = GUILD_ID
    interaction.channel = server.house
    interaction.user = MEMBERS[user_id]
    interaction.response = MagicMock()
    interaction.response.is_done.return_value = False

    async def answer(*_args: Any, **_kwargs: Any) -> None:
        interaction.response.is_done.return_value = True

    interaction.response.defer = AsyncMock(side_effect=answer)
    interaction.response.send_message = AsyncMock(side_effect=answer)
    interaction.followup = MagicMock()
    interaction.followup.send = AsyncMock()
    interaction.delete_original_response = AsyncMock()
    return interaction


def private_reply(interaction: MagicMock) -> str:
    """The one private answer to a pressed button, checked to ping nobody."""
    interaction.response.defer.assert_awaited_once_with(ephemeral=True, thinking=True)
    interaction.followup.send.assert_awaited_once()
    kwargs = interaction.followup.send.await_args.kwargs
    assert kwargs["ephemeral"] is True
    assert kwargs["allowed_mentions"].to_dict() == NO_PING
    (text,) = interaction.followup.send.await_args.args
    return str(text)


COOLING = (
    "♪ Give him a second: he answers you once every "
    f"{count(int(TALK_COOLDOWN.total_seconds()), 'second')}, "
    "pokes and mentions together."
)
NOT_RAISED = "♪ Poke sent, but it didn't raise his Wellbeing: "


COUNTED = (
    f" ・ Wellbeing +{WELLBEING_PER_POKE} (now {50 + WELLBEING_PER_POKE}) ・ "
    f"{count(POKE_CREDITS_PER_DAY - 1, 'poke')} left today"
)


def no_private_reply(interaction: MagicMock) -> None:
    """A poke that counted closes its private thinking message and says nothing."""
    interaction.followup.send.assert_not_awaited()
    interaction.delete_original_response.assert_awaited_once_with()


def house_posts(server: FakeServer) -> list[str]:
    """What Wisp posted in his House.

    A post that tags the poker pings only them; every other post pings nobody.
    """
    posts = server.house.send.await_args_list
    for post in posts:
        tagged = str(post.args[0]).startswith(f"♪ <@{FIRST}> ")
        pings = PING_FIRST if tagged else NO_PING
        assert post.kwargs["allowed_mentions"].to_dict() == pings
    return [str(post.args[0]) for post in posts]


class HeaviestChoice(random.Random):
    """Picks the most heavily weighted poke flavor."""

    def choices(  # type: ignore[override]
        self,
        population: Sequence[PokeFlavor],
        weights: Sequence[float] | None = None,
        *,
        cum_weights: Sequence[float] | None = None,
        k: int = 1,
    ) -> list[PokeFlavor]:
        assert weights is not None
        heaviest = max(range(len(population)), key=lambda index: weights[index])
        return [population[heaviest]]


@pytest.fixture
def poke(
    bot: app.WispBot, ai: AsyncMock, clock: Clock, server: FakeServer
) -> Callable[..., Awaitable[MagicMock]]:
    """Press Poke Wisp as a member, with pokes that roll their likeliest flavor."""
    bot.talk.rng = HeaviestChoice()
    button = PokeButton()

    async def press(user_id: int = FIRST) -> MagicMock:
        interaction = make_interaction(server, bot, user_id)
        await button.callback(interaction)
        return interaction

    return press


Press = Callable[..., Awaitable[MagicMock]]


async def test_poke_posts_who_poked_and_his_reaction_in_the_house(
    bot: app.WispBot, ai: AsyncMock, server: FakeServer, poke: Press
) -> None:
    await lay(bot, Stage.TEEN)
    await enroll(bot, FIRST)
    await bot.players.set_name(GUILD_ID, FIRST, "Aria")
    ai.return_value = "hehe stop that tickles"

    pressed = await poke()

    assert house_posts(server) == [
        f"♪ <@{FIRST}> poked WiSP{COUNTED}\nhehe stop that tickles"
    ]
    no_private_reply(pressed)
    (prompt,) = prompts(ai)
    assert "You're a Teen" in prompt.system
    assert "Aria just poked you." in prompt.user
    assert "It tickled, and you giggle." in prompt.user


async def test_each_poke_and_mention_logs_how_long_it_took(
    bot: app.WispBot,
    cog: Conversation,
    ai: AsyncMock,
    message: MessageFactory,
    poke: Press,
    caplog: pytest.LogCaptureFixture,
) -> None:
    await lay(bot, Stage.TEEN)

    with caplog.at_level(logging.INFO, logger="wisp"):
        await poke()
        await cog.on_message(message.to_wisp("hi there", author=MEMBERS[SECOND]))

    timings = [
        record.getMessage()
        for record in caplog.records
        if record.getMessage().startswith("Answered a ")
    ]
    assert [re.sub(r"[0-9.]+ s$", "N s", line) for line in timings] == [
        f"Answered a poke in guild {GUILD_ID} in N s",
        f"Answered a mention in guild {GUILD_ID} in N s",
    ]
    assert not any("hi there" in record.getMessage() for record in caplog.records)


async def test_poking_the_egg_uses_the_egg_voice(
    bot: app.WispBot, ai: AsyncMock, server: FakeServer, poke: Press
) -> None:
    await lay(bot, Stage.EGG, Phase.EGG)
    await enroll(bot, FIRST)
    ai.return_value = "*the shell giggles and rolls*"

    pressed = await poke()

    assert house_posts(server) == [
        f"♪ <@{FIRST}> poked the egg\n*the shell giggles and rolls*"
    ]
    assert private_reply(pressed) == NOT_RAISED + "he hasn't hatched yet."
    (prompt,) = prompts(ai)
    assert "Member1 pokes the egg. The poke tickled: a ticklish egg." in prompt.user


async def test_a_quiet_house_means_the_poke_wakes_him(
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    cog: Conversation,
    clock: Clock,
    poke: Press,
) -> None:
    await lay(bot)
    await cog.on_message(message("anyone here", author=MEMBERS[SECOND]))
    clock.advance(POKE_SLEEP_AFTER)

    await poke()

    (prompt,) = prompts(ai)
    assert "this poke woke you up" in prompt.user


def house_pictures(server: FakeServer) -> list[str | None]:
    """The picture attached to each House post, or None for text only."""
    return [
        post.kwargs["file"].filename if "file" in post.kwargs else None
        for post in server.house.send.await_args_list
    ]


@pytest.mark.parametrize(
    ("stage", "pictures"),
    [
        (Stage.BABY, {"babypoke.mp4"}),
        (Stage.CHILD, {"childpoke.mp4"}),
        (Stage.TEEN, {"teenpoke.mp4"}),
        (Stage.ADULT, {"adultpoke.mp4"}),
        (Stage.ROCKSTAR, {"rockstarpoke.mp4"}),
        (Stage.OLD_FOGEY, {"oldfogeypoke.mp4"}),
    ],
)
async def test_waking_him_shows_his_stages_wake_video(
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    cog: Conversation,
    clock: Clock,
    server: FakeServer,
    poke: Press,
    stage: Stage,
    pictures: set[str],
) -> None:
    await lay(bot, stage)
    await cog.on_message(message("anyone here", author=MEMBERS[SECOND]))
    clock.advance(POKE_SLEEP_AFTER)

    await poke()

    (prompt,) = prompts(ai)
    assert "this poke woke you up" in prompt.user
    (shown,) = house_pictures(server)
    assert shown in pictures


@pytest.mark.parametrize(
    ("stage", "picture"),
    [
        (Stage.BABY, "babysleep.gif"),
        (Stage.TEEN, "teensleep.gif"),
        (Stage.ADULT, "adultannoyed.gif"),
        (Stage.ROCKSTAR, None),
    ],
)
async def test_without_a_video_waking_him_shows_his_annoyed_then_sleeping_gif(
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    cog: Conversation,
    clock: Clock,
    server: FakeServer,
    poke: Press,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    stage: Stage,
    picture: str | None,
) -> None:
    (tmp_path / "naps").mkdir()
    for name in ("babysleep.gif", "teensleep.gif", "adultsleep.gif"):
        (tmp_path / "naps" / name).write_bytes(b"GIF89a")
    (tmp_path / assets.MOOD_GIFS).mkdir(parents=True)
    (tmp_path / assets.MOOD_GIFS / "adultannoyed.gif").write_bytes(b"GIF89a")
    monkeypatch.setattr(assets, "ASSETS_DIR", tmp_path)
    await lay(bot, stage)
    await cog.on_message(message("anyone here", author=MEMBERS[SECOND]))
    clock.advance(POKE_SLEEP_AFTER)

    await poke()

    assert house_pictures(server) == [picture]


async def test_a_poke_that_does_not_wake_him_has_no_picture(
    bot: app.WispBot, ai: AsyncMock, server: FakeServer, poke: Press
) -> None:
    await lay(bot, Stage.BABY)

    await poke()

    assert "woke you up" not in prompts(ai)[0].user
    assert house_pictures(server) == [None]


async def test_a_sleepy_egg_has_no_nap_picture(
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    cog: Conversation,
    clock: Clock,
    server: FakeServer,
    poke: Press,
) -> None:
    await lay(bot, Stage.EGG, Phase.EGG)
    await cog.on_message(message("anyone here", author=MEMBERS[SECOND]))
    clock.advance(POKE_SLEEP_AFTER)

    await poke()

    assert "a sleepy egg" in prompts(ai)[0].user
    assert house_pictures(server) == [None]


async def test_one_member_poking_again_and_again_makes_him_mad(
    bot: app.WispBot, ai: AsyncMock, clock: Clock, poke: Press
) -> None:
    await lay(bot)
    for _ in range(POKE_FED_UP_AT):
        await poke(FIRST)
        clock.advance(TALK_COOLDOWN)

    feelings = [prompt.user for prompt in prompts(ai)]
    assert all("It tickled" in user for user in feelings[: POKE_MAD_AT - 1])
    assert all("in a row now" in user for user in feelings[POKE_MAD_AT - 1 : -1])
    assert "times or more in a row" in feelings[-1]


async def test_pokes_from_different_members_never_make_him_mad(
    bot: app.WispBot, ai: AsyncMock, clock: Clock, poke: Press
) -> None:
    await lay(bot)
    for member in (FIRST, SECOND, THIRD):
        await poke(member)
        clock.advance(timedelta(seconds=1))

    assert all("It tickled" in prompt.user for prompt in prompts(ai))


async def test_a_pause_ends_the_poke_streak(
    bot: app.WispBot, ai: AsyncMock, clock: Clock, poke: Press
) -> None:
    await lay(bot)
    for _ in range(POKE_MAD_AT - 1):
        await poke(FIRST)
        clock.advance(TALK_COOLDOWN)
    clock.advance(POKE_STREAK_GAP)

    await poke(FIRST)

    assert "It tickled" in prompts(ai)[-1].user


@pytest.mark.parametrize(
    ("phase", "stage", "moment"),
    [
        (Phase.EGG, Stage.EGG, Moment.EGG_POKE),
        (Phase.ALIVE, Stage.BABY, Moment.POKED),
        (Phase.ALIVE, Stage.ADULT, Moment.POKED),
    ],
)
async def test_poke_falls_back_to_a_canned_line_when_the_ai_fails(
    bot: app.WispBot,
    ai: AsyncMock,
    server: FakeServer,
    poke: Press,
    phase: Phase,
    stage: Stage,
    moment: Moment,
) -> None:
    await lay(bot, stage, phase)
    await enroll(bot, FIRST)
    ai.side_effect = OUTAGE

    pressed = await poke()

    report, post = house_posts(server)
    assert report.startswith("Error in WiSP's AI voice: AllProvidersFailed")
    heading, line = post.split("\n")
    assert heading.startswith(f"♪ <@{FIRST}> poked")
    assert any(
        line in {text.format(name="Member1") for text in LINES[(moment, feeling)]}
        for feeling in Mood
    )
    if phase is Phase.EGG:
        assert private_reply(pressed) == NOT_RAISED + "he hasn't hatched yet."
    else:
        no_private_reply(pressed)


async def test_banned_members_cannot_poke(
    bot: app.WispBot, ai: AsyncMock, server: FakeServer, poke: Press
) -> None:
    await lay(bot)
    await bot.players.set_offense(GUILD_ID, FIRST, 1, START + timedelta(days=1), False)

    pressed = await poke()

    assert private_reply(pressed) == "♪ WiSP isn't answering you right now."
    server.house.send.assert_not_awaited()
    ai.assert_not_awaited()


@pytest.mark.parametrize("phase", [None, Phase.DEAD])
async def test_nobody_to_poke_without_a_life(
    bot: app.WispBot,
    ai: AsyncMock,
    server: FakeServer,
    poke: Press,
    phase: Phase | None,
) -> None:
    if phase is not None:
        await lay(bot, Stage.ADULT, phase)

    pressed = await poke()

    assert private_reply(pressed) == "♪ There's nobody to poke right now."
    server.house.send.assert_not_awaited()
    ai.assert_not_awaited()


async def test_a_poke_waits_out_the_cooldown(
    bot: app.WispBot, ai: AsyncMock, server: FakeServer, clock: Clock, poke: Press
) -> None:
    await lay(bot)
    await poke()
    clock.advance(TALK_COOLDOWN - timedelta(seconds=1))

    again = await poke()

    assert private_reply(again) == COOLING
    assert len(house_posts(server)) == 1
    assert ai.await_count == 1

    clock.advance(timedelta(seconds=1))
    await poke()
    assert ai.await_count == 2


async def test_pokes_and_mentions_share_one_cooldown(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    clock: Clock,
    poke: Press,
) -> None:
    await lay(bot)
    await poke()
    said = message.to_wisp("hi again")
    await cog.on_message(said)

    said.reply.assert_not_awaited()

    clock.advance(TALK_COOLDOWN)
    await cog.on_message(message.to_wisp("hello"))
    pressed = await poke()

    assert private_reply(pressed) == COOLING
    assert ai.await_count == 2


async def test_a_poke_earns_nothing(
    bot: app.WispBot, ai: AsyncMock, poke: Press
) -> None:
    life = await lay(bot)
    ai.return_value = "hey! <pickles>love</pickles><note>pokes a lot</note>"

    await poke()

    player = await bot.players.get(GUILD_ID, FIRST)
    assert (player.bond, player.pickle_stance) == (0, None)
    assert await bot.notes.recent(GUILD_ID, FIRST) == []
    assert (
        await bot.activity_log.people_since(GUILD_ID, START - timedelta(days=30)) == 0
    )
    after = await bot.lives.current(GUILD_ID)
    assert after is not None
    assert (after.health, after.growth) == (life.health, life.growth)


async def test_a_failed_house_post_is_reported_and_the_poke_still_answered(
    bot: app.WispBot, server: FakeServer, poke: Press
) -> None:
    await lay(bot)
    await enroll(bot, FIRST)
    server.house.send.side_effect = [
        discord.Forbidden(MagicMock(status=403), "Missing Permissions"),
        None,
    ]

    pressed = await poke()

    report = server.house.send.await_args_list[1].args[0]
    assert report.startswith("Error in posting to WiSP's House: Forbidden")
    no_private_reply(pressed)


async def test_a_database_failure_is_reported_where_the_button_was_pressed(
    bot: app.WispBot, server: FakeServer, poke: Press, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken = AsyncMock(side_effect=pymysql.err.OperationalError(2003, "down"))
    monkeypatch.setattr(bot.lives, "current", broken)

    pressed = await poke()

    (report,) = reports(server)
    assert report.startswith("Error in the Poke WiSP button: OperationalError")
    pressed.followup.send.assert_awaited_once()


async def test_poke_button_survives_restart(
    bot: app.WispBot, server: FakeServer
) -> None:
    button = PokeButton()
    assert (button.item.label, button.item.custom_id) == ("Poke WiSP", "wisp:poke")
    match = PokeButton.__discord_ui_compiled_template__.fullmatch("wisp:poke")
    assert match is not None
    restored = await PokeButton.from_custom_id(
        make_interaction(server, bot), MagicMock(spec=discord.ui.Button), match
    )
    assert isinstance(restored, PokeButton)


# ---
# Chat credit
# ---


async def mention_times(
    cog: Conversation,
    clock: Clock,
    message: MessageFactory,
    times: int,
    user_id: int = FIRST,
) -> None:
    for _ in range(times):
        await cog.on_message(message.to_wisp("hello", author=MEMBERS[user_id]))
        clock.advance(TALK_COOLDOWN)


async def poke_times(clock: Clock, poke: Press, times: int) -> None:
    for _ in range(times):
        await poke()
        clock.advance(TALK_COOLDOWN)


async def current(bot: app.WispBot) -> Life:
    life = await bot.lives.current(GUILD_ID)
    assert life is not None
    return life


async def test_the_first_three_mentions_a_day_add_five_wellbeing_each(
    cog: Conversation,
    bot: app.WispBot,
    clock: Clock,
    message: MessageFactory,
    db: Database,
) -> None:
    await lay(bot)
    await enroll(bot, FIRST)

    await mention_times(cog, clock, message, 4)

    assert (await current(bot)).wellbeing == 65.0
    rows = await db.fetchall(f"SELECT kind FROM {db.t('interactions')}")
    assert rows == [{"kind": "chat"}] * 3


async def test_a_fourth_mention_does_not_restart_the_wellbeing_stretch(
    cog: Conversation, bot: app.WispBot, clock: Clock, message: MessageFactory
) -> None:
    await lay(bot)
    await enroll(bot, FIRST)
    await mention_times(cog, clock, message, 3)
    life = await current(bot)
    life.wellbeing_stretch = 3600.0
    await bot.lives.save(GUILD_ID, life)

    await mention_times(cog, clock, message, 1)

    assert (await current(bot)).wellbeing_stretch == 3600.0


async def test_the_first_three_pokes_a_day_add_five_wellbeing_each(
    bot: app.WispBot, clock: Clock, poke: Press, db: Database
) -> None:
    life = await lay(bot)
    life.wellbeing_stretch = 3600.0
    await bot.lives.save(GUILD_ID, life)
    await enroll(bot, FIRST)

    await poke_times(clock, poke, 4)

    after = await current(bot)
    assert (after.wellbeing, after.wellbeing_stretch) == (65.0, 0.0)
    rows = await db.fetchall(f"SELECT kind FROM {db.t('interactions')}")
    assert rows == [{"kind": "poke"}] * 3


async def test_a_counted_poke_says_what_it_did_and_what_is_left(
    bot: app.WispBot, server: FakeServer, clock: Clock, poke: Press
) -> None:
    await lay(bot)
    await enroll(bot, FIRST)

    first = await poke()
    clock.advance(TALK_COOLDOWN)
    second = await poke()

    left = POKE_CREDITS_PER_DAY - 1
    no_private_reply(first)
    no_private_reply(second)
    heads = [post.split("\n")[0] for post in house_posts(server)]
    assert heads == [
        f"♪ <@{FIRST}> poked WiSP ・ Wellbeing +{WELLBEING_PER_POKE} "
        f"(now {50 + WELLBEING_PER_POKE}) ・ {count(left, 'poke')} left today",
        f"♪ <@{FIRST}> poked WiSP ・ Wellbeing +{WELLBEING_PER_POKE} "
        f"(now {50 + 2 * WELLBEING_PER_POKE}) ・ {count(left - 1, 'poke')} left today",
    ]


async def test_a_poke_past_the_daily_limit_says_so(
    bot: app.WispBot, clock: Clock, poke: Press
) -> None:
    await lay(bot)
    await enroll(bot, FIRST)
    await poke_times(clock, poke, POKE_CREDITS_PER_DAY)

    pressed = await poke()

    assert private_reply(pressed) == (
        f"{NOT_RAISED}you've used your {count(POKE_CREDITS_PER_DAY, 'poke')} for today."
    )


async def test_a_poke_that_wakes_him_says_so(
    bot: app.WispBot, ai: AsyncMock, poke: Press
) -> None:
    await lay_napping(bot)
    await enroll(bot, FIRST)

    pressed = await poke()

    assert private_reply(pressed) == (
        f"{NOT_RAISED}he was napping, so you woke him up cranky."
    )


async def test_a_poke_while_frozen_says_he_is_frozen(
    bot: app.WispBot, poke: Press
) -> None:
    await lay(bot)
    await enroll(bot, FIRST)
    await bot.settings.update(GUILD_ID, frozen=True)

    pressed = await poke()

    assert private_reply(pressed) == (
        f"{NOT_RAISED}WiSP is frozen right now, "
        "so nothing can change until staff unfreeze him."
    )
    assert (await current(bot)).wellbeing == 50.0


async def test_a_poke_from_a_member_without_a_feeding_role_says_so(
    bot: app.WispBot, poke: Press
) -> None:
    await lay(bot)
    await bot.players.activate(GUILD_ID, FIRST, START)

    pressed = await poke()

    assert private_reply(pressed) == (
        f"{NOT_RAISED}you don't have a role that can feed WiSP."
    )


async def test_a_poke_before_opening_the_board_says_so(
    bot: app.WispBot, poke: Press
) -> None:
    await lay(bot)
    await bot.settings.add_role(GUILD_ID, QUALIFYING_ROLE)

    pressed = await poke()

    assert private_reply(pressed) == (f"{NOT_RAISED}you haven't joined yet.")


async def test_the_chat_point_is_paid_once_a_day_across_chats_and_pokes(
    cog: Conversation,
    bot: app.WispBot,
    clock: Clock,
    message: MessageFactory,
    poke: Press,
) -> None:
    await lay(bot)
    await enroll(bot, FIRST)

    await mention_times(cog, clock, message, 1)
    await poke_times(clock, poke, 1)
    await mention_times(cog, clock, message, 1)
    await poke_times(clock, poke, 1)

    assert await points(bot, FIRST) == CHAT_POINTS
    assert await bot.activity_log.chats_today(GUILD_ID, FIRST, clock.now) == 2
    assert await bot.activity_log.pokes_today(GUILD_ID, FIRST, clock.now) == 2


async def test_a_member_who_cannot_feed_earns_no_credit_and_restarts_nothing(
    cog: Conversation,
    bot: app.WispBot,
    message: MessageFactory,
    poke: Press,
    clock: Clock,
    db: Database,
) -> None:
    life = await lay(bot)
    life.wellbeing_stretch = 1800.0
    await bot.lives.save(GUILD_ID, life)
    await bot.settings.add_role(GUILD_ID, QUALIFYING_ROLE)
    said = message.to_wisp("hello")

    await cog.on_message(said)
    clock.advance(TALK_COOLDOWN)
    pressed = await poke()

    assert reply_text(said) == "hey you"
    assert private_reply(pressed) == NOT_RAISED + "you haven't joined yet."
    assert await db.fetchall(f"SELECT id FROM {db.t('interactions')}") == []
    after = await current(bot)
    assert (after.wellbeing, after.wellbeing_stretch) == (50.0, 1800.0)
    assert await points(bot, FIRST) == 0


async def test_credits_start_again_at_utc_midnight(
    cog: Conversation, bot: app.WispBot, clock: Clock, message: MessageFactory
) -> None:
    await lay(bot)
    await enroll(bot, FIRST)
    clock.now = datetime(2026, 10, 23, 23, 50, tzinfo=UTC)

    await mention_times(cog, clock, message, 3)
    clock.now = datetime(2026, 10, 24, 0, 5, tzinfo=UTC)
    await mention_times(cog, clock, message, 1)

    assert (await current(bot)).wellbeing == 70.0


async def test_chatting_earns_no_bond_growth_or_caretaking(
    cog: Conversation, bot: app.WispBot, message: MessageFactory
) -> None:
    life = await lay(bot)
    await enroll(bot, FIRST)

    await cog.on_message(message.to_wisp("hello"))

    after = await bot.lives.current(GUILD_ID)
    assert after is not None and life.id is not None
    assert (after.health, after.growth) == (life.health, life.growth)
    assert (await bot.players.get(GUILD_ID, FIRST)).bond == 0
    assert await bot.activity_log.caretakers(GUILD_ID, life.id, START) == 0
    assert await bot.activity_log.latest_interactor(GUILD_ID, life.id) is None


async def test_a_member_who_cannot_feed_is_answered_without_credit(
    cog: Conversation,
    bot: app.WispBot,
    message: MessageFactory,
    poke: Press,
    clock: Clock,
) -> None:
    await lay(bot)
    await bot.settings.add_role(GUILD_ID, QUALIFYING_ROLE)
    said = message.to_wisp("hello")

    await cog.on_message(said)
    clock.advance(TALK_COOLDOWN)
    pressed = await poke()

    assert reply_text(said) == "hey you"
    assert private_reply(pressed) == NOT_RAISED + "you haven't joined yet."
    assert await points(bot, FIRST) == 0


async def test_a_failed_credit_is_reported_and_the_mention_still_answered(
    cog: Conversation,
    bot: app.WispBot,
    message: MessageFactory,
    server: FakeServer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await lay(bot)
    await enroll(bot, FIRST)
    broken = AsyncMock(side_effect=pymysql.err.OperationalError(2003, "down"))
    monkeypatch.setattr(bot.activity_log, "record_interaction", broken)
    said = message.to_wisp("hello")

    await cog.on_message(said)

    assert reply_text(said) == "hey you"
    (report,) = reports(server)
    assert report.startswith("Error in talking in WiSP's House: OperationalError")
    assert await points(bot, FIRST) == 0


async def test_a_failed_credit_is_reported_and_the_poke_still_answered(
    bot: app.WispBot,
    server: FakeServer,
    poke: Press,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await lay(bot)
    await enroll(bot, FIRST)
    broken = AsyncMock(side_effect=pymysql.err.OperationalError(2003, "down"))
    monkeypatch.setattr(bot.activity_log, "record_interaction", broken)

    pressed = await poke()

    (report,) = reports(server)
    assert report.startswith("Error in the Poke WiSP button: OperationalError")
    assert (
        private_reply(pressed)
        == NOT_RAISED + "something went wrong, and the error is posted in this channel."
    )
    posted = [str(call.args[0]) for call in server.house.send.await_args_list]
    assert any(text.startswith(f"♪ <@{FIRST}> poked WiSP") for text in posted)
    assert await points(bot, FIRST) == 0


# ---
# Meeting through chat
# ---


async def test_chat_credits_on_three_days_make_him_meet_a_mentioner(
    cog: Conversation,
    bot: app.WispBot,
    clock: Clock,
    message: MessageFactory,
    server: FakeServer,
) -> None:
    await lay(bot)
    await enroll(bot, FIRST)

    for _ in range(2):
        await cog.on_message(message.to_wisp("hello"))
        clock.advance(timedelta(days=1))
    server.house.send.assert_not_awaited()
    assert (await bot.players.get(GUILD_ID, FIRST)).met_at is None

    await cog.on_message(message.to_wisp("hello"))

    assert (await bot.players.get(GUILD_ID, FIRST)).met_at is not None
    server.house.send.assert_awaited_once()
    (button,) = server.house.send.await_args.kwargs["view"].children
    assert button.item.custom_id == f"wisp:name:{FIRST}"


async def test_chat_credits_on_three_days_make_him_meet_a_poker(
    bot: app.WispBot, clock: Clock, server: FakeServer, poke: Press
) -> None:
    await lay(bot)
    await enroll(bot, FIRST)

    for _ in range(2):
        await poke()
        clock.advance(timedelta(days=1))
    assert (await bot.players.get(GUILD_ID, FIRST)).met_at is None

    await poke()

    assert (await bot.players.get(GUILD_ID, FIRST)).met_at is not None
    posted = [call.args[0] for call in server.house.send.await_args_list]
    assert any(str(text).startswith(f"♪ <@{FIRST}> poked WiSP") for text in posted)
    assert any(
        call.kwargs.get("view") is not None
        for call in server.house.send.await_args_list
    )


async def test_a_failed_meeting_is_reported_and_the_mention_still_answered(
    cog: Conversation,
    bot: app.WispBot,
    message: MessageFactory,
    server: FakeServer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await lay(bot)
    await enroll(bot, FIRST)
    broken = AsyncMock(side_effect=pymysql.err.OperationalError(2003, "down"))
    monkeypatch.setattr(bot.activity_log, "distinct_days", broken)
    said = message.to_wisp("hello")

    await cog.on_message(said)

    assert reply_text(said) == "hey you"
    (report,) = reports(server)
    assert report.startswith("Error in talking in WiSP's House: OperationalError")
    assert await points(bot, FIRST) == CHAT_POINTS


# ---
# Asleep in the House
# ---


async def test_a_mention_while_napping_gets_sleepy_noises_and_no_credit(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    db: Database,
) -> None:
    await lay_napping(bot)
    await enroll(bot, FIRST)
    before = await current(bot)
    mention = message.to_wisp("wake up sleepyhead")

    await cog.on_message(mention)

    assert is_line(reply_text(mention), Moment.NAP_TALK)
    ai.assert_not_awaited()
    assert await db.fetchall(f"SELECT kind FROM {db.t('interactions')}") == []
    assert (await current(bot)).wellbeing == before.wellbeing


async def test_he_never_chimes_in_while_napping(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
) -> None:
    await lay_napping(bot)
    cog.rng = FixedRandom(0.0)

    await cog.on_message(message("this mix is wild"))

    ai.assert_not_awaited()
    server.house.send.assert_not_awaited()


async def test_a_poke_wakes_him_cranky_with_no_wellbeing_plus(
    bot: app.WispBot,
    ai: AsyncMock,
    clock: Clock,
    server: FakeServer,
    poke: Press,
    db: Database,
) -> None:
    await lay_napping(bot)
    await enroll(bot, FIRST)
    before = await current(bot)

    await poke()

    woken = await current(bot)
    assert not is_napping(woken)
    assert woken.woken_left == WOKEN_FOR.total_seconds()
    assert woken.cranky_until == clock.now + CRANKY_FOR
    assert woken.wellbeing == before.wellbeing
    assert await db.fetchall(f"SELECT kind FROM {db.t('interactions')}") == []
    (prompt,) = prompts(ai)
    assert "woken up from a nap" in prompt.system
    assert "this poke woke you up" in prompt.user
    (shown,) = house_pictures(server)
    assert shown == "adultpoke.mp4"


async def test_waking_him_with_the_lights_on_leaves_the_lights_post_open(
    bot: app.WispBot, server: FakeServer, poke: Press
) -> None:
    await lay_napping(bot)
    before = await current(bot)

    await poke()

    server.house.fetch_message.assert_not_awaited()
    server.nap_post.edit.assert_not_awaited()
    woken = await current(bot)
    assert is_open(woken, Chore.NAP)
    assert woken.nap_message_id == NAP_POST_ID
    assert woken.wellbeing == before.wellbeing


async def test_a_poke_while_he_is_up_is_an_ordinary_poke(
    bot: app.WispBot, clock: Clock, poke: Press
) -> None:
    await lay_napping(bot)
    await enroll(bot, FIRST)
    await poke()
    clock.advance(TALK_COOLDOWN)

    await poke()

    life = await current(bot)
    assert life.wellbeing == 50 + WELLBEING_PER_POKE
    assert life.woken_left == WOKEN_FOR.total_seconds()
    assert life.cranky_until == clock.now - TALK_COOLDOWN + CRANKY_FOR


async def test_a_mention_while_he_is_up_gets_an_ai_answer_and_credit(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    clock: Clock,
    poke: Press,
) -> None:
    await lay_napping(bot)
    await enroll(bot, FIRST)
    await poke()
    clock.advance(TALK_COOLDOWN)
    mention = message.to_wisp("why are you up")

    await cog.on_message(mention)

    assert reply_text(mention) == "hey you"
    assert len(prompts(ai)) == 2
    assert await points(bot, FIRST) == CHAT_POINTS


async def test_he_chimes_in_while_a_poke_has_him_up(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
    clock: Clock,
) -> None:
    life = await lay_napping(bot)
    assert wake(life, clock.now) is True
    await bot.lives.save(GUILD_ID, life)
    cog.rng = FixedRandom(0.0)

    await cog.on_message(message("this mix is wild"))

    ai.assert_awaited_once()
    server.house.send.assert_awaited_once()


async def test_waking_him_after_lights_off_leaves_that_post_alone(
    bot: app.WispBot, server: FakeServer, poke: Press
) -> None:
    life = await lay_napping(bot)
    life.lights_left = 0.0
    await bot.lives.save(GUILD_ID, life)

    await poke()

    server.house.fetch_message.assert_not_awaited()
    server.nap_post.edit.assert_not_awaited()
    assert is_woken(await current(bot))


# ---
# Telling people he is sick
# ---

SICK = [
    pytest.param(Stage.BABY, 10.0, 0.0, Moment.POX_BABY_TALK, id="baby-pox"),
    pytest.param(Stage.TEEN, 10.0, 0.0, Moment.POX_TALK, id="teen-pox"),
    pytest.param(Stage.BABY, 0.0, 10.0, Moment.COLD_BABY_TALK, id="baby-cold"),
    pytest.param(Stage.ADULT, 0.0, 10.0, Moment.COLD_TALK, id="adult-cold"),
    pytest.param(Stage.CHILD, 10.0, 10.0, Moment.POX_TALK, id="child-both"),
]


PICTURE_CASES = [pytest.param(*case.values[:3], id=case.id) for case in SICK]


def sick_pool(stage: Stage, pox: float) -> set[str]:
    return set(POX_PICTURES[stage] if pox > 0 else COLD_PICTURES)


def reply_picture(message: MagicMock) -> str | None:
    file = message.reply.await_args.kwargs.get("file")
    return None if file is None else str(file.filename)


async def lay_sick(bot: app.WispBot, stage: Stage, pox: float, cold: float) -> None:
    life = await lay(bot, stage)
    life.cold_left = pox
    life.sniffles_left = cold
    await bot.lives.save(GUILD_ID, life)


@pytest.mark.parametrize(("stage", "pox", "cold"), PICTURE_CASES)
async def test_a_sick_reply_carries_one_picture_from_the_sickness_pool(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    stage: Stage,
    pox: float,
    cold: float,
) -> None:
    await lay_sick(bot, stage, pox, cold)
    bot.talk.rng = SHOWS
    said = message.to_wisp("how are you")

    await cog.on_message(said)

    assert reply_text(said) == "hey you"
    assert reply_picture(said) in sick_pool(stage, pox)


async def test_outside_its_chance_a_sick_reply_has_no_picture(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay_sick(bot, Stage.TEEN, 10.0, 0.0)
    bot.talk.rng = FixedRoll(SICK_TALK_PICTURE_CHANCE)
    ai.return_value = "lol achoo"
    said = message.to_wisp("how are you")

    await cog.on_message(said)

    assert reply_text(said) == "lol achoo"
    assert reply_picture(said) is None


@pytest.mark.parametrize(("stage", "pox", "cold", "moment"), SICK)
async def test_a_sick_fallback_line_says_what_he_has_with_a_picture(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    stage: Stage,
    pox: float,
    cold: float,
    moment: Moment,
) -> None:
    await lay_sick(bot, stage, pox, cold)
    bot.talk.rng = SHOWS
    ai.side_effect = OUTAGE
    said = message.to_wisp("how are you")

    await cog.on_message(said)

    assert is_line(reply_text(said), moment)
    assert reply_picture(said) in sick_pool(stage, pox)


async def test_a_healthy_reply_has_no_picture(
    cog: Conversation, bot: app.WispBot, message: MessageFactory
) -> None:
    await lay(bot, Stage.TEEN)
    said = message.to_wisp("how are you")

    await cog.on_message(said)

    assert reply_picture(said) is None


async def test_a_picture_missing_from_disk_is_skipped(
    cog: Conversation,
    bot: app.WispBot,
    message: MessageFactory,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    (tmp_path / "moments").mkdir()
    (tmp_path / "moments" / "sneeze.gif").write_bytes(b"GIF89a")
    monkeypatch.setattr(assets, "ASSETS_DIR", tmp_path)
    await lay_sick(bot, Stage.TEEN, 10.0, 0.0)
    bot.talk.rng = SHOWS
    said = message.to_wisp("how are you")

    await cog.on_message(said)

    assert reply_picture(said) == "sneeze.gif"


async def test_with_no_picture_on_disk_the_sick_reply_is_words_only(
    cog: Conversation,
    bot: app.WispBot,
    message: MessageFactory,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(assets, "ASSETS_DIR", tmp_path)
    await lay_sick(bot, Stage.TEEN, 0.0, 10.0)
    bot.talk.rng = SHOWS
    said = message.to_wisp("how are you")

    await cog.on_message(said)

    assert reply_text(said) == "hey you"
    assert reply_picture(said) is None


@pytest.mark.parametrize(("stage", "pox", "cold"), PICTURE_CASES)
async def test_a_sick_poke_posts_one_picture_from_the_pool(
    bot: app.WispBot,
    ai: AsyncMock,
    server: FakeServer,
    poke: Press,
    stage: Stage,
    pox: float,
    cold: float,
) -> None:
    await lay_sick(bot, stage, pox, cold)
    bot.talk.rng = SHOWS

    await poke()

    (picture,) = house_pictures(server)
    assert picture in sick_pool(stage, pox)


async def test_outside_its_chance_a_sick_poke_has_no_picture(
    bot: app.WispBot, ai: AsyncMock, server: FakeServer, poke: Press
) -> None:
    await lay_sick(bot, Stage.ADULT, 0.0, 10.0)
    bot.talk.rng = FixedRoll(SICK_TALK_PICTURE_CHANCE)

    await poke()

    assert house_pictures(server) == [None]


@pytest.mark.parametrize(("stage", "pox", "cold", "moment"), SICK)
async def test_a_sick_poke_falls_back_to_a_line_that_says_what_he_has(
    bot: app.WispBot,
    ai: AsyncMock,
    server: FakeServer,
    poke: Press,
    stage: Stage,
    pox: float,
    cold: float,
    moment: Moment,
) -> None:
    await lay_sick(bot, stage, pox, cold)
    ai.side_effect = OUTAGE

    await poke()

    _report, post = house_posts(server)
    assert is_line(post.split("\n")[1], moment)


async def test_a_healthy_poke_has_no_picture(
    bot: app.WispBot, server: FakeServer, poke: Press
) -> None:
    await lay(bot, Stage.TEEN)

    await poke()

    assert house_pictures(server) == [None]


async def test_a_refused_sick_picture_still_sends_the_words(
    cog: Conversation,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
) -> None:
    await lay_sick(bot, Stage.TEEN, 10.0, 0.0)
    bot.talk.rng = SHOWS
    said = message.to_wisp("how are you")
    refused = discord.HTTPException(MagicMock(status=400), "Invalid Form Body")
    said.reply.side_effect = [refused, None]

    await cog.on_message(said)

    first, second = said.reply.await_args_list
    assert first.kwargs["file"].filename in sick_pool(Stage.TEEN, 10.0)
    assert first.kwargs["file"].fp.closed
    assert "file" not in second.kwargs
    assert first.args == second.args == ("hey you",)
    (report,) = reports(server)
    assert report.startswith("Error in attaching the sick reply picture: HTTPException")


async def test_a_refused_sick_picture_is_reported_once_per_streak(
    cog: Conversation,
    bot: app.WispBot,
    clock: Clock,
    server: FakeServer,
    message: MessageFactory,
) -> None:
    await lay_sick(bot, Stage.TEEN, 10.0, 0.0)
    bot.talk.rng = SHOWS
    refused = discord.HTTPException(MagicMock(status=400), "Invalid Form Body")
    for _ in range(2):
        said = message.to_wisp("how are you")
        said.reply.side_effect = [refused, None]
        await cog.on_message(said)
        clock.advance(TALK_COOLDOWN)

    assert len(reports(server)) == 1


def test_both_pictures_of_a_two_file_pool_can_be_picked() -> None:
    life = new_egg(1, START)
    life.phase = Phase.ALIVE
    life.stage = Stage.ADULT
    life.sniffles_left = 10.0
    rng = random.Random(7)

    picked = {
        picture.name
        for picture in (sick_talk_image(life, rng) for _ in range(40))
        if picture is not None
    }

    assert picked == set(COLD_PICTURES)


# ---
# Pictures
# ---

SEEN = "A cat waving hello."


def attachment(content_type: str | None, url: str = "https://cdn/pic") -> MagicMock:
    found = MagicMock(spec=discord.Attachment)
    found.content_type = content_type
    found.url = url
    return found


def sticker(kind: discord.StickerFormatType, url: str) -> MagicMock:
    found = MagicMock(spec=discord.StickerItem)
    found.format = kind
    found.url = url
    return found


def embed(
    image: str | None = None,
    thumbnail: str | None = None,
    *,
    kind: str = "gifv",
    proxy: str | None = None,
) -> MagicMock:
    found = MagicMock(spec=discord.Embed)
    found.type = kind
    found.image = MagicMock(url=image, proxy_url=proxy)
    found.thumbnail = MagicMock(url=thumbnail, proxy_url=None)
    return found


@pytest.fixture
def vision(bot: app.WispBot, monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    """Wisp's eyes; each test sets what they describe or raises."""
    describe = AsyncMock(return_value=SEEN)
    monkeypatch.setattr(bot.vision, "describe", describe)
    return describe


async def say_with_picture(
    cog: Conversation,
    message: MessageFactory,
    *,
    attachments: Sequence[MagicMock] = (),
    stickers: Sequence[MagicMock] = (),
    embeds: Sequence[MagicMock] = (),
    text: str = "look at this",
) -> MagicMock:
    sent = message.to_wisp(text)
    sent.attachments = list(attachments)
    sent.stickers = list(stickers)
    sent.embeds = list(embeds)
    await cog.on_message(sent)
    return sent


@pytest.mark.parametrize("kind", ["image/png", "image/jpeg", "image/webp", "image/gif"])
async def test_an_image_attachment_is_described_for_his_prompt(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    vision: AsyncMock,
    message: MessageFactory,
    kind: str,
) -> None:
    await lay(bot)
    await say_with_picture(cog, message, attachments=[attachment(kind, "https://a")])
    vision.assert_awaited_once_with("https://a")
    (prompt,) = prompts(ai)
    assert f"They sent a picture: {SEEN}" in prompt.user
    assert "look at this" in prompt.user


async def test_the_first_picture_wins_attachment_then_sticker_then_embed(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    vision: AsyncMock,
    message: MessageFactory,
) -> None:
    await lay(bot)
    await say_with_picture(
        cog,
        message,
        attachments=[
            attachment("video/mp4", "https://video"),
            attachment("image/png", "https://first"),
        ],
        stickers=[sticker(discord.StickerFormatType.png, "https://sticker")],
        embeds=[embed(image="https://embed")],
    )
    vision.assert_awaited_once_with("https://first")


async def test_a_sticker_image_is_described(
    cog: Conversation,
    bot: app.WispBot,
    vision: AsyncMock,
    message: MessageFactory,
) -> None:
    await lay(bot)
    await say_with_picture(
        cog,
        message,
        stickers=[
            sticker(discord.StickerFormatType.lottie, "https://lottie"),
            sticker(discord.StickerFormatType.apng, "https://sticker"),
        ],
        embeds=[embed(image="https://embed")],
    )
    vision.assert_awaited_once_with("https://sticker")


@pytest.mark.parametrize(
    ("found", "link"),
    [
        (
            embed(image="https://tenor/image", thumbnail="https://tenor/thumb"),
            "https://tenor/image",
        ),
        (embed(thumbnail="https://giphy/thumb"), "https://giphy/thumb"),
    ],
)
async def test_an_embeds_image_or_thumbnail_is_described(
    cog: Conversation,
    bot: app.WispBot,
    vision: AsyncMock,
    message: MessageFactory,
    found: MagicMock,
    link: str,
) -> None:
    await lay(bot)
    await say_with_picture(cog, message, embeds=[embed(), found])
    vision.assert_awaited_once_with(link)


async def test_a_picture_only_message_still_reaches_him(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    vision: AsyncMock,
    message: MessageFactory,
) -> None:
    await lay(bot)
    sent = message(f"<@{WISP_ID}>", mentions=[WISP])
    sent.attachments = [attachment("image/gif")]
    await cog.on_message(sent)
    (prompt,) = prompts(ai)
    assert "(no words)" in prompt.user
    assert f"They sent a picture: {SEEN}" in prompt.user


async def test_a_baby_gets_the_description_too(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    vision: AsyncMock,
    message: MessageFactory,
) -> None:
    await lay(bot, Stage.BABY)
    await say_with_picture(cog, message, attachments=[attachment("image/png")])
    assert f"They sent a picture: {SEEN}" in prompts(ai)[0].user


@pytest.mark.parametrize("phase", [Phase.EGG, Phase.HATCHING])
async def test_the_egg_sees_nothing_and_makes_no_vision_call(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    vision: AsyncMock,
    message: MessageFactory,
    phase: Phase,
) -> None:
    await lay(bot, Stage.EGG, phase)
    await say_with_picture(cog, message, attachments=[attachment("image/png")])
    vision.assert_not_awaited()
    assert "picture" not in prompts(ai)[0].user


@pytest.mark.parametrize(
    "failure",
    [
        ProviderError("picture is too big"),
        ProviderError("HTTP 503"),
        ProviderError("timed out"),
    ],
)
async def test_a_picture_he_cannot_read_is_said_so_and_logged_not_posted(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    vision: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
    caplog: pytest.LogCaptureFixture,
    failure: ProviderError,
) -> None:
    await lay(bot)
    vision.side_effect = failure
    with caplog.at_level(logging.WARNING, logger="wisp"):
        sent = await say_with_picture(
            cog, message, attachments=[attachment("image/gif")]
        )
    (prompt,) = prompts(ai)
    assert "couldn't see right now" in prompt.user
    assert SEEN not in prompt.user
    assert reply_text(sent) == "hey you"
    assert reports(server) == []
    assert str(failure) in caplog.text


async def test_no_picture_means_no_vision_call(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    vision: AsyncMock,
    message: MessageFactory,
) -> None:
    await lay(bot)
    await say_with_picture(
        cog,
        message,
        attachments=[attachment("video/mp4"), attachment(None)],
        stickers=[sticker(discord.StickerFormatType.lottie, "https://lottie")],
        embeds=[embed()],
    )
    vision.assert_not_awaited()
    assert "picture" not in prompts(ai)[0].user


async def test_a_picture_in_a_line_not_aimed_at_him_is_never_described(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    vision: AsyncMock,
    message: MessageFactory,
) -> None:
    await lay(bot)
    sent = message("lovely")
    sent.attachments = [attachment("image/png")]
    await cog.on_message(sent)
    vision.assert_not_awaited()


@pytest.mark.parametrize("kind", ["link", "video", "rich", "article"])
async def test_a_link_preview_is_not_a_picture(
    cog: Conversation,
    bot: app.WispBot,
    vision: AsyncMock,
    message: MessageFactory,
    kind: str,
) -> None:
    await lay(bot)
    preview = embed(thumbnail="https://soundcloud/art", kind=kind)
    await say_with_picture(cog, message, embeds=[preview])
    vision.assert_not_awaited()


async def test_an_embed_picture_comes_from_the_media_proxy_when_given(
    cog: Conversation,
    bot: app.WispBot,
    vision: AsyncMock,
    message: MessageFactory,
) -> None:
    await lay(bot)
    found = embed(
        image="https://tenor/image", kind="image", proxy="https://proxy/image"
    )
    await say_with_picture(cog, message, embeds=[found])
    vision.assert_awaited_once_with("https://proxy/image")


# ---
# Embeds that arrive late
# ---

GIF_LINK = "https://tenor.com/view/cat-wave-123"


@pytest.fixture(autouse=True)
def no_embed_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("cogs.conversation.VISION_EMBED_WAIT", timedelta(0))


def refetched(server: FakeServer, *, embeds: Sequence[MagicMock]) -> None:
    """Make the House's next fetch of a message return it with `embeds`."""
    later = MagicMock(spec=discord.Message)
    later.attachments = []
    later.stickers = []
    later.embeds = list(embeds)
    server.house.fetch_message = AsyncMock(return_value=later)


async def test_an_embed_added_after_the_message_is_read_on_a_second_look(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    vision: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
) -> None:
    await lay(bot)
    refetched(server, embeds=[embed(thumbnail="https://tenor/late.gif")])
    sent = await say_with_picture(cog, message, text=f"look {GIF_LINK}")
    server.house.fetch_message.assert_awaited_once_with(sent.id)
    vision.assert_awaited_once_with("https://tenor/late.gif")
    assert f"They sent a picture: {SEEN}" in prompts(ai)[0].user


async def test_a_failed_second_look_means_no_picture(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    vision: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
) -> None:
    await lay(bot)
    server.house.fetch_message = AsyncMock(
        side_effect=discord.NotFound(MagicMock(status=404, reason="gone"), "gone")
    )
    sent = await say_with_picture(cog, message, text=f"look {GIF_LINK}")
    vision.assert_not_awaited()
    assert "picture" not in prompts(ai)[0].user
    assert reply_text(sent) == "hey you"


async def test_a_link_that_never_gets_a_picture_is_looked_at_once(
    cog: Conversation,
    bot: app.WispBot,
    vision: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
) -> None:
    await lay(bot)
    refetched(server, embeds=[])
    await say_with_picture(cog, message, text=f"look {GIF_LINK}")
    server.house.fetch_message.assert_awaited_once()
    vision.assert_not_awaited()


async def test_no_second_look_without_a_link(
    cog: Conversation,
    bot: app.WispBot,
    vision: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
) -> None:
    await lay(bot)
    refetched(server, embeds=[])
    await say_with_picture(cog, message, text="no link here")
    server.house.fetch_message.assert_not_awaited()
    vision.assert_not_awaited()


async def test_no_second_look_when_the_picture_is_already_there(
    cog: Conversation,
    bot: app.WispBot,
    vision: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
) -> None:
    await lay(bot)
    refetched(server, embeds=[])
    await say_with_picture(
        cog,
        message,
        text=f"look {GIF_LINK}",
        embeds=[embed(thumbnail="https://tenor/now.gif")],
    )
    server.house.fetch_message.assert_not_awaited()
    vision.assert_awaited_once_with("https://tenor/now.gif")


async def test_his_prompt_says_he_got_over_his_monster_pox(
    bot: app.WispBot, ai: AsyncMock, poke: Press
) -> None:
    life = await lay(bot, Stage.TEEN)
    life.had_cold = True
    await bot.lives.save(GUILD_ID, life)
    await enroll(bot, FIRST)
    ai.return_value = "all better"

    await poke()

    (prompt,) = prompts(ai)
    assert "Earlier in this life you had Monster Pox" in prompt.system
    assert "If anyone asks, you're all better." in prompt.system


async def test_his_prompt_names_who_helped_him_and_the_wisps_before_him(
    bot: app.WispBot, ai: AsyncMock, poke: Press
) -> None:
    gone = new_egg(1, START - timedelta(days=40))
    gone.phase = Phase.DEAD
    gone.stage = gone.peak_stage = Stage.CHILD
    gone.hatched_at = START - timedelta(days=39)
    gone.ended_at = START - timedelta(days=36)
    await bot.lives.insert(GUILD_ID, gone)
    life = new_egg(2, START - timedelta(days=20))
    life.phase = Phase.ALIVE
    life.stage = life.peak_stage = Stage.TEEN
    life.hatched_at = life.stage_started_at = START - timedelta(days=19)
    life = await bot.lives.insert(GUILD_ID, life)
    assert life.id is not None
    await enroll(bot, FIRST)
    await bot.players.set_name(GUILD_ID, FIRST, "Aria")
    entry = Entry(EntryKind.MEDICINE, Stage.CHILD, FIRST, START)
    await bot.story.add(GUILD_ID, life.id, [entry])
    ai.return_value = "hi"

    await poke()

    (prompt,) = prompts(ai)
    assert "Aria gave you medicine and cured your cold." in prompt.system
    assert "- WiSP v1 faded away as a Child after 3 days." in prompt.system


async def test_his_prompt_tells_what_happens_in_the_episodes_he_watched(
    bot: app.WispBot, ai: AsyncMock, poke: Press
) -> None:
    life = new_egg(1, START - timedelta(days=20))
    life.phase = Phase.ALIVE
    life.stage = life.peak_stage = Stage.TEEN
    life.hatched_at = life.stage_started_at = START - timedelta(days=19)
    life = await bot.lives.insert(GUILD_ID, life)
    assert life.id is not None
    await enroll(bot, FIRST)
    await bot.gifts.record(
        GUILD_ID, life.id, FIRST, WANTED_GIFT, True, START, stage=Stage.BABY
    )
    ai.return_value = "hi"

    await poke()

    (prompt,) = prompts(ai)
    llama = TV_SHOWS[0]
    assert f"- Llama Brain, episode 1: {llama.plots[0]}" in prompt.system
    assert llama.plots[1] not in prompt.system


# ---
# Long memory
# ---


@pytest.fixture
def remembering(
    bot: app.WispBot, long_memory: MemoryStore, embedder: AsyncMock
) -> MemoryStore:
    bot.memory = long_memory
    bot.embedder = embedder
    return long_memory


async def test_what_was_said_to_him_comes_back_in_a_later_prompt(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    clock: Clock,
    message: MessageFactory,
    remembering: MemoryStore,
) -> None:
    await lay(bot)
    await enroll(bot, FIRST)
    await bot.players.set_name(GUILD_ID, FIRST, "Aria")
    ai.return_value = "poor pup"
    await cog.on_message(message.to_wisp("my dog is sick", author=MEMBERS[FIRST]))
    clock.advance(MEMORY_RECENT_SKIP + timedelta(seconds=1))
    ai.return_value = "hi"

    await cog.on_message(message.to_wisp("how is my dog", author=MEMBERS[FIRST]))

    assert 'Aria said: "my dog is sick" You said: "poor pup"' in prompts(ai)[-1].system


async def test_a_parroted_answer_is_asked_for_again(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay(bot)
    ai.side_effect = [
        "Member1: pides más que Hacienda, sabes?",
        "yo solo pido canciones",
    ]
    said = message.to_wisp("pides más que Hacienda, sabes?")

    await cog.on_message(said)

    assert reply_text(said) == "yo solo pido canciones"
    assert ai.await_count == 2


async def test_an_answer_that_keeps_parroting_gets_a_canned_line(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay(bot)
    ai.return_value = "pides más que Hacienda, sabes?"
    said = message.to_wisp("pides más que Hacienda, sabes?")

    await cog.on_message(said)

    assert reply_text(said) != "pides más que Hacienda, sabes?"
    assert ai.await_count == 2


async def test_a_canned_fallback_is_not_kept(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    remembering: MemoryStore,
) -> None:
    await lay(bot)
    await enroll(bot, FIRST)
    ai.side_effect = AllProvidersFailed([("groq", "down")])

    await cog.on_message(message.to_wisp("my dog", author=MEMBERS[FIRST]))

    assert await remembering.count() == 0


async def test_the_egg_keeps_nothing_and_looks_nothing_up(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    embedder: AsyncMock,
    message: MessageFactory,
    remembering: MemoryStore,
) -> None:
    await lay(bot, phase=Phase.EGG)
    await enroll(bot, FIRST)
    ai.return_value = "crackle"

    await cog.on_message(message.to_wisp("my dog", author=MEMBERS[FIRST]))

    assert await remembering.count() == 0
    embedder.for_search.assert_not_awaited()


async def test_a_poke_looks_nothing_up(
    bot: app.WispBot,
    ai: AsyncMock,
    embedder: AsyncMock,
    poke: Press,
    remembering: MemoryStore,
) -> None:
    await lay(bot)
    await enroll(bot, FIRST)
    ai.return_value = "hey"

    await poke()

    embedder.for_search.assert_not_awaited()
    assert await remembering.count() == 0


async def test_his_custom_emojis_are_kept_by_name(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    clock: Clock,
    message: MessageFactory,
    remembering: MemoryStore,
) -> None:
    await lay(bot)
    await enroll(bot, FIRST)
    give_emojis(bot, "wisp_love")
    ai.return_value = "poor pup :wisp_love:"

    await cog.on_message(message.to_wisp("my dog", author=MEMBERS[FIRST]))

    (hit,) = await remembering.from_member(
        GUILD_ID, FIRST, [1.0, 0.0, 0.0, 0.01], clock.now + timedelta(hours=1)
    )
    assert ":wisp_love:" in hit.memory.reply
    assert "<" not in hit.memory.reply


# ---
# Mood gifs in his answers
# ---


class FixedRoll(HeaviestChoice):
    """Rolls `roll` for every chance and picks the likeliest poke flavor."""

    def __init__(self, roll: float) -> None:
        super().__init__(0)
        self.roll = roll

    def random(self) -> float:
        return self.roll


class Rolls(random.Random):
    """Rolls `rolls` in order, one per chance."""

    def __init__(self, *rolls: float) -> None:
        super().__init__(0)
        self.rolls = list(rolls)

    def random(self) -> float:
        return self.rolls.pop(0)


SHOWS = FixedRoll(0.0)
HIDES = FixedRoll(MOOD_TALK_PICTURE_CHANCE)


def living(stage: Stage = Stage.ADULT, **fields: Any) -> Life:
    life = new_egg(1, START - timedelta(days=20))
    life.phase = Phase.ALIVE
    life.stage = life.peak_stage = stage
    life.hatched_at = life.stage_started_at = START - timedelta(days=19)
    life.health = 80.0
    life.wellbeing = 80.0
    for name, value in fields.items():
        setattr(life, name, value)
    return life


def with_tantrum() -> Life:
    life = living()
    open_tantrum(life)
    return life


def with_mess() -> Life:
    life = living()
    open_mess(life)
    return life


@pytest.mark.parametrize(
    ("life", "text", "expected"),
    [
        pytest.param(
            living(health=FADING_BELOW - 1), "lol", MoodGif.ANGRY, id="starving"
        ),
        pytest.param(with_tantrum(), "lol", MoodGif.ANGRY, id="tantrum"),
        pytest.param(
            living(cranky_until=START + timedelta(hours=1)),
            "lol",
            MoodGif.ANNOYED,
            id="cranky",
        ),
        pytest.param(with_mess(), "lol", MoodGif.ANNOYED, id="mess"),
        pytest.param(
            living(wellbeing=LONELY_BELOW - 1), "lol", MoodGif.CRY, id="lonely"
        ),
        pytest.param(
            living(health=HANGRY_BELOW - 1, wellbeing=LONELY_BELOW - 1),
            "lol",
            MoodGif.CRY,
            id="hangry-and-lonely",
        ),
        pytest.param(living(health=HANGRY_BELOW - 1), "hm", None, id="just-hangry"),
        pytest.param(living(), "lol that's good", MoodGif.LOL, id="laughs"),
        pytest.param(living(), "hey you", None, id="happy"),
    ],
)
def test_his_feelings_pick_the_mood_gif(
    life: Life, text: str, expected: MoodGif | None
) -> None:
    assert talk_mood(life, text, START) is expected


@pytest.mark.parametrize(
    "text",
    [
        "LOL ok",
        "lmao",
        "lmfao stop",
        "haha",
        "Hahaha that's great",
        "hehehe",
        "*laughs*",
        "*giggles and spins*",
        "*starts laughing*",
        "*chuckles*",
        "lmaooo",
        "lolol",
        "hahaaa",
        "ahaha",
        "(*giggles*)",
    ],
)
def test_words_that_laugh(text: str) -> None:
    assert talk_mood(living(), text, START) is MoodGif.LOL


@pytest.mark.parametrize(
    "text",
    [
        "a lollipop",
        "lolly",
        "ha",
        "he said",
        "laugh it off",
        "shaha",
        "*waves*",
        "*hugs* please dont laugh at me *pouts*",
        "* laughs *",
    ],
)
def test_words_that_do_not_laugh(text: str) -> None:
    assert talk_mood(living(), text, START) is None


def test_he_laughs_along_when_the_member_laughs() -> None:
    assert talk_mood(living(), "you're silly", START, "lmao wisp") is MoodGif.LOL
    assert talk_mood(living(), "you're silly", START, "hi wisp") is None


def test_a_bad_mood_beats_laughing_along() -> None:
    life = living(wellbeing=LONELY_BELOW - 1)

    assert talk_mood(life, "you're silly", START, "lol") is MoodGif.CRY


def test_the_lol_gif_shows_for_what_the_member_said() -> None:
    life = living(stage=Stage.TEEN)

    assert talk_image(life, "ok", START, SHOWS, heard="hahaha") is not None
    assert talk_image(life, "ok", START, SHOWS) is None


@pytest.mark.parametrize(
    "face", ["<:wisp_lol:123>", "<:wisp_rofl:456>", "<a:wisp_lol:789>"]
)
def test_his_laughing_face_always_brings_the_lol_gif(face: str) -> None:
    life = living(stage=Stage.TEEN)

    picture = talk_image(life, f"you're silly {face}", START, HIDES)

    assert picture is not None
    assert "lol" in picture.name


def test_a_bad_mood_beats_his_laughing_face() -> None:
    life = living(stage=Stage.TEEN, wellbeing=LONELY_BELOW - 1)

    assert talk_mood(life, "ok <:wisp_lol:123>", START) is MoodGif.CRY
    assert talk_image(life, "ok <:wisp_lol:123>", START, HIDES) is None


def test_his_other_faces_do_not_laugh() -> None:
    assert talk_mood(living(), "hi <:wisp_happy:123>", START) is MoodGif.HAPPY
    assert talk_mood(living(), "hi :wisp_lol:", START) is None


def test_the_mood_gif_shows_only_within_its_chance() -> None:
    life = living(stage=Stage.TEEN)

    assert talk_image(life, "lol", START, FixedRoll(0.0)) is not None
    assert talk_image(life, "lol", START, HIDES) is None


def test_a_laughing_teen_gets_both_of_his_lol_gifs() -> None:
    life = living(stage=Stage.TEEN)
    rng = random.Random(5)

    picked = {
        picture.name
        for picture in (talk_image(life, "haha", START, rng) for _ in range(80))
        if picture is not None
    }

    assert picked == {"teenlol.gif", "teenlol2.gif"}


def test_a_sick_picture_wins_over_his_mood() -> None:
    life = living(stage=Stage.TEEN, cold_left=10.0)

    picture = talk_image(life, "lol", START, SHOWS)

    assert picture is not None
    assert picture.name in POX_PICTURES[Stage.TEEN]


@pytest.mark.parametrize(
    ("pox", "cold"),
    [pytest.param(10.0, 0.0, id="pox"), pytest.param(0.0, 10.0, id="cold")],
)
def test_a_sick_answer_outside_its_chance_has_no_mood_gif_either(
    pox: float, cold: float
) -> None:
    life = living(stage=Stage.TEEN, cold_left=pox, sniffles_left=cold)

    assert talk_image(life, "lol", START, Rolls(SICK_TALK_PICTURE_CHANCE, 0.0)) is None


def test_a_sick_picture_shows_only_within_its_chance() -> None:
    life = living(stage=Stage.TEEN, sniffles_left=10.0)
    rng = random.Random(11)

    shown = sum(talk_image(life, "hm", START, rng) is not None for _ in range(400))

    assert 0.25 * 400 < shown < 0.45 * 400


def test_the_egg_shows_no_mood_gif() -> None:
    assert talk_image(new_egg(1, START), "lol", START, SHOWS) is None


def test_a_missing_mood_gif_means_no_picture(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(assets, "ASSETS_DIR", tmp_path)

    assert talk_image(living(), "lol", START, SHOWS) is None


async def test_a_reply_that_laughs_can_carry_his_lol_gif(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay(bot, Stage.ADULT)
    bot.talk.rng = SHOWS
    ai.return_value = "lol you're funny"
    said = message.to_wisp("tell me a joke")

    await cog.on_message(said)

    assert reply_text(said) == "lol you're funny"
    assert reply_picture(said) == "adultlol.gif"


async def test_outside_its_chance_a_laughing_reply_has_no_picture(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay(bot, Stage.ADULT)
    bot.talk.rng = HIDES
    ai.return_value = "lol you're funny"
    said = message.to_wisp("tell me a joke")

    await cog.on_message(said)

    assert reply_picture(said) is None


async def test_a_lonely_fallback_line_can_carry_his_crying_gif(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    life = await lay(bot, Stage.ROCKSTAR)
    life.wellbeing = LONELY_BELOW - 1
    await bot.lives.save(GUILD_ID, life)
    bot.talk.rng = SHOWS
    ai.side_effect = OUTAGE
    said = message.to_wisp("how are you")

    await cog.on_message(said)

    assert reply_picture(said) == "rockstarcry.gif"


async def test_the_egg_answers_without_a_mood_gif(
    cog: Conversation, bot: app.WispBot, ai: AsyncMock, message: MessageFactory
) -> None:
    await lay(bot, Stage.EGG, Phase.EGG)
    bot.talk.rng = SHOWS
    ai.return_value = "*the shell giggles*"
    said = message.to_wisp("hello egg")

    await cog.on_message(said)

    assert reply_picture(said) is None


async def test_a_poke_during_a_tantrum_can_carry_his_angry_gif(
    bot: app.WispBot, ai: AsyncMock, server: FakeServer, poke: Press
) -> None:
    life = await lay(bot, Stage.CHILD)
    open_tantrum(life)
    await bot.lives.save(GUILD_ID, life)
    bot.talk.rng = SHOWS

    await poke()

    assert house_pictures(server) == ["childangry.gif"]


async def test_a_poke_reaction_that_laughs_can_carry_his_lol_gif(
    bot: app.WispBot, ai: AsyncMock, server: FakeServer, poke: Press
) -> None:
    await lay(bot, Stage.OLD_FOGEY)
    bot.talk.rng = SHOWS
    ai.return_value = "hehe that tickles"

    await poke()

    assert house_pictures(server) == ["oldfogeylol.gif"]


@pytest.mark.parametrize(
    ("face", "expected"),
    [
        ("wisp_skeptical", "teen-adultconfused.gif"),
        ("wisp_meh", "teen-adultsus.gif"),
        ("wisp_wink", "teen-adultcocky.gif"),
        ("wisp_happy", "teen-adulthappy.gif"),
        ("wisp_shocked", "teen-adultsurprised.gif"),
    ],
)
@pytest.mark.parametrize("stage", [Stage.TEEN, Stage.ADULT])
def test_his_face_brings_its_gif(stage: Stage, face: str, expected: str) -> None:
    picture = talk_image(living(stage=stage), f"oh <:{face}:12>", START, SHOWS)

    assert picture is not None and picture.name == expected


@pytest.mark.parametrize("face", ["wisp_yawn", "wisp_sleepy"])
def test_a_sleepy_face_brings_a_sleepy_gif(face: str) -> None:
    picture = talk_image(living(stage=Stage.TEEN), f"<a:{face}:12>", START, SHOWS)

    assert picture is not None
    assert picture.name in {"teen-adultsleepy.gif", "teen-adultsleepy2.gif"}


def test_a_face_gif_shows_only_within_its_chance() -> None:
    life = living(stage=Stage.TEEN)

    assert talk_image(life, "oh <:wisp_wink:12>", START, HIDES) is None


@pytest.mark.parametrize("stage", [Stage.BABY, Stage.CHILD, Stage.ROCKSTAR])
def test_a_face_brings_nothing_where_the_stage_has_no_gif(stage: Stage) -> None:
    assert talk_image(living(stage=stage), "<:wisp_wink:12>", START, SHOWS) is None


def test_laughing_beats_his_other_faces() -> None:
    assert talk_mood(living(), "haha <:wisp_wink:12>", START) is MoodGif.LOL


def test_a_bad_mood_beats_his_face() -> None:
    assert talk_mood(with_mess(), "<:wisp_happy:12>", START) is MoodGif.ANNOYED


def test_the_first_face_with_a_gif_counts() -> None:
    text = "<:wisp_sad:1> then <:wisp_wink:2> <:wisp_happy:3>"

    assert talk_mood(living(), text, START) is MoodGif.COCKY


# ---
# Limits on his AI
# ---


@pytest.fixture
def members_not_staff(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    """Every member counts as not staff, so the limits apply to them."""
    check = AsyncMock(return_value=False)
    monkeypatch.setattr(conversation, "is_known_staff", check)
    return check


async def set_limits(bot: app.WispBot, **values: int) -> None:
    await bot.settings.update(
        GUILD_ID, limits_json=limits_to_json(replace(Limits(), **values))
    )


async def test_a_member_past_their_daily_ai_hears_he_is_tired_once(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    clock: Clock,
    members_not_staff: AsyncMock,
) -> None:
    await lay(bot)
    await set_limits(bot, member_day=2)
    for index in range(2):
        clock.advance(TALK_COOLDOWN)
        said = message.to_wisp(f"hi {index}")
        await cog.on_message(said)
        assert reply_text(said) == "hey you"

    clock.advance(TALK_COOLDOWN)
    third = message.to_wisp("one more?")
    await cog.on_message(third)
    assert reply_text(third) in TIRED_LINES

    clock.advance(TALK_COOLDOWN)
    fourth = message.to_wisp("pleeease")
    await cog.on_message(fourth)
    fourth.reply.assert_not_awaited()
    fourth.add_reaction.assert_not_awaited()
    assert ai.await_count == 2

    someone_else = message.to_wisp("my turn", author=MEMBERS[SECOND])
    await cog.on_message(someone_else)
    assert reply_text(someone_else) == "hey you"

    clock.advance(timedelta(days=1))
    next_day = message.to_wisp("good morning")
    await cog.on_message(next_day)
    assert reply_text(next_day) == "hey you"


async def test_staff_are_never_limited(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    clock: Clock,
    members_not_staff: AsyncMock,
) -> None:
    await lay(bot)
    await set_limits(bot, member_day=1, server_day=1)
    members_not_staff.return_value = True
    for index in range(3):
        clock.advance(TALK_COOLDOWN)
        said = message.to_wisp(f"staff here {index}")
        await cog.on_message(said)
        assert reply_text(said) == "hey you"
    assert ai.await_count == 3


async def test_the_server_running_out_tires_him_for_everyone(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    members_not_staff: AsyncMock,
) -> None:
    await lay(bot)
    await set_limits(bot, server_day=1)
    first = message.to_wisp("hi")
    await cog.on_message(first)
    assert reply_text(first) == "hey you"

    second = message.to_wisp("me too", author=MEMBERS[SECOND])
    await cog.on_message(second)
    assert reply_text(second) in TIRED_LINES
    assert ai.await_count == 1


async def test_a_member_talking_too_fast_is_told_to_slow_down_once(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    clock: Clock,
    members_not_staff: AsyncMock,
) -> None:
    await lay(bot)
    await set_limits(bot, member_minute=2)
    said = []
    for index in range(4):
        clock.advance(TALK_COOLDOWN)
        said.append(message.to_wisp(f"quick {index}"))
        await cog.on_message(said[-1])

    assert ai.await_count == 2
    assert reply_text(said[2]) in SLOW_LINES
    said[3].reply.assert_not_awaited()
    said[3].add_reaction.assert_awaited_once_with(WAIT_REACTION)

    clock.advance(timedelta(minutes=1))
    later = message.to_wisp("ok calm now")
    await cog.on_message(later)
    assert reply_text(later) == "hey you"


async def test_the_egg_says_it_is_resting_in_its_own_way(
    cog: Conversation,
    bot: app.WispBot,
    message: MessageFactory,
    members_not_staff: AsyncMock,
) -> None:
    await lay(bot, Stage.EGG, Phase.EGG)
    await set_limits(bot, server_day=1)
    await cog.on_message(message.to_wisp("hi"))
    other = message.to_wisp("hi egg", author=MEMBERS[SECOND])
    await cog.on_message(other)
    assert reply_text(other) in TIRED_EGG_LINES


async def test_his_ai_reads_only_the_start_of_a_long_message(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    members_not_staff: AsyncMock,
) -> None:
    await lay(bot)
    await set_limits(bot, chat_chars=50)
    await cog.on_message(message.to_wisp("a" * 40 + " " + "TAILEND" * 100))
    (prompt,) = prompts(ai)
    assert "TAILENDTAILEND" not in prompt.user


async def test_no_chime_in_once_the_server_has_used_its_ai(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
    server: FakeServer,
    clock: Clock,
) -> None:
    await lay(bot)
    await set_limits(bot, server_day=1)
    bot.ai_gate.spend(GUILD_ID, SECOND, clock.now)
    cog.rng = FixedRandom(0.0)
    await cog.on_message(message("this mix is wild"))
    ai.assert_not_awaited()
    server.house.send.assert_not_awaited()


async def test_chime_ins_ask_the_light_providers_first(
    cog: Conversation,
    bot: app.WispBot,
    ai: AsyncMock,
    message: MessageFactory,
) -> None:
    await lay(bot)
    cog.rng = FixedRandom(0.0)
    await cog.on_message(message("this mix is wild"))
    assert ai.await_args is not None
    assert ai.await_args.kwargs == {"light": True}


async def test_a_poke_past_the_limit_still_counts_without_ai(
    bot: app.WispBot,
    ai: AsyncMock,
    clock: Clock,
    server: FakeServer,
    poke: Press,
    members_not_staff: AsyncMock,
) -> None:
    await lay(bot)
    await set_limits(bot, member_day=1)
    await poke()
    assert ai.await_args is not None
    assert ai.await_args.kwargs == {"light": True}

    clock.advance(TALK_COOLDOWN)
    await poke()
    clock.advance(TALK_COOLDOWN)
    await poke()

    assert ai.await_count == 1
    posts = house_posts(server)
    assert len(posts) == 3
    tired = posts[1].split("\n", 1)[1]
    assert tired in TIRED_LINES
    assert "\n" not in posts[2]
    assert posts[2].startswith(f"♪ <@{FIRST}> poked WiSP")


# ---
# The helper role
# ---


async def test_talking_to_him_gives_the_helper_role(
    cog: Conversation,
    bot: app.WispBot,
    message: MessageFactory,
    ai: AsyncMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await lay(bot)
    give = AsyncMock()
    monkeypatch.setattr(conversation, "give_caretaker", give)
    spoken = message.to_wisp("hi")
    spoken.author = MagicMock(spec=discord.Member, id=FIRST, bot=False)

    await cog.on_message(spoken)

    give.assert_awaited_once_with(bot, spoken.guild, spoken.author)
