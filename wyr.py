"""Would-you-rather: /wyr, /add-wyr and a daily post.

Votes are hidden until the poll closes, then the split and who picked what are revealed.
Polls, user-added questions and which questions were already used are saved in the data
directory (the Railway volume), so open polls keep working after a redeploy.
"""

import asyncio
import json
import logging
import random
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

logger = logging.getLogger("cantina_bot.wyr")

BANK_FILE = Path(__file__).with_name("wyr_questions.json")
MANUAL_VOTE_DURATION = timedelta(minutes=15)
DAILY_VOTE_DURATION = timedelta(hours=3)
DAILY_POST_TIME = time(hour=20, minute=0)
DAILY_POST_WINDOW = timedelta(minutes=30)  # if the bot was down at 20:00, still post until 20:30
MAX_OPTION_LENGTH = 300
MAX_VOTER_LIST_CHARS = 900
VOTE_A = "a"
VOTE_B = "b"


def _question_key(a: str, b: str) -> str:
    return f"{a.strip().lower()}||{b.strip().lower()}"


def _load_bank() -> list[dict]:
    try:
        with BANK_FILE.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        logger.error("Could not load %s: %s", BANK_FILE.name, exc)
        return []
    return [
        {"a": q["a"], "b": q["b"]}
        for q in raw.get("wyr", [])
        if isinstance(q, dict) and q.get("a") and q.get("b")
    ]


class WyrStore:
    def __init__(self, data_dir: Path):
        self.file = data_dir / "wyr_state.json"
        self.lock = asyncio.Lock()
        self.bank = _load_bank()
        self.user_questions: list[dict] = []
        self.used: set[str] = set()
        self.polls: dict[str, dict] = {}
        self.last_daily: Optional[str] = None
        self._load()

    def _load(self):
        if not self.file.exists():
            return
        try:
            with self.file.open("r", encoding="utf-8") as handle:
                raw = json.load(handle)
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Could not read %s, starting fresh: %s", self.file, exc)
            return
        self.user_questions = [q for q in raw.get("user_questions", []) if q.get("a") and q.get("b")]
        self.used = set(raw.get("used", []))
        self.polls = raw.get("polls", {})
        self.last_daily = raw.get("last_daily")

    def _write(self, snapshot: dict):
        try:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.file.with_suffix(".tmp")
            with tmp.open("w", encoding="utf-8") as handle:
                json.dump(snapshot, handle, ensure_ascii=False, indent=2)
            tmp.replace(self.file)
        except OSError as exc:
            logger.warning("Could not save would-you-rather state: %s", exc)

    async def save_locked(self):
        snapshot = {
            "user_questions": self.user_questions,
            "used": sorted(self.used),
            "polls": self.polls,
            "last_daily": self.last_daily,
        }
        await asyncio.to_thread(self._write, snapshot)

    def all_questions(self) -> list[dict]:
        return self.bank + self.user_questions

    def pick_locked(self) -> Optional[dict]:
        questions = self.all_questions()
        if not questions:
            return None
        unused = [q for q in questions if _question_key(q["a"], q["b"]) not in self.used]
        if not unused:  # went through all of them: start over
            self.used.clear()
            unused = questions
        question = random.choice(unused)
        self.used.add(_question_key(question["a"], question["b"]))
        return question


def _poll_embed(poll: dict) -> discord.Embed:
    ends_at = int(datetime.fromisoformat(poll["ends_at"]).timestamp())
    votes = len(poll["votes"])
    embed = discord.Embed(
        title="🤔 Would you rather…",
        description=(
            f"🅰️ **{poll['a']}**\n\n*— or —*\n\n🅱️ **{poll['b']}**\n\n"
            f"Votes are secret until <t:{ends_at}:t> (<t:{ends_at}:R>). You can change your mind until then."
        ),
        color=discord.Color.purple(),
    )
    embed.set_footer(text=f"🗳️ {votes} vote{'s' if votes != 1 else ''} so far" + (f" · Daily WYR {poll['daily']}" if poll.get("daily") else ""))
    return embed


def _voter_list(user_ids: list[str]) -> str:
    if not user_ids:
        return "*nobody*"
    text = ""
    for index, user_id in enumerate(user_ids):
        piece = f"<@{user_id}> "
        if len(text) + len(piece) > MAX_VOTER_LIST_CHARS:
            text += f"…and {len(user_ids) - index} more"
            break
        text += piece
    return text.strip()


def _result_embed(poll: dict) -> discord.Embed:
    a_voters = [uid for uid, choice in poll["votes"].items() if choice == VOTE_A]
    b_voters = [uid for uid, choice in poll["votes"].items() if choice == VOTE_B]
    total = len(a_voters) + len(b_voters)

    def pct(count: int) -> str:
        return f"{round(100 * count / total)}%" if total else "0%"

    if total == 0:
        verdict = "Nobody voted. Cowards, all of you."
    elif len(a_voters) == len(b_voters):
        verdict = "Perfectly split. This server is two kinds of unwell."
    elif min(len(a_voters), len(b_voters)) == 0:
        verdict = "Unanimous. Nobody here is surprised."
    else:
        winner = "🅰️" if len(a_voters) > len(b_voters) else "🅱️"
        verdict = f"{winner} wins. The minority has some explaining to do."

    embed = discord.Embed(title="🔔 Would you rather… results", description=verdict, color=discord.Color.gold())
    embed.add_field(name=f"🅰️ {poll['a']}"[:256], value=f"**{pct(len(a_voters))}** ({len(a_voters)})\n{_voter_list(a_voters)}", inline=False)
    embed.add_field(name=f"🅱️ {poll['b']}"[:256], value=f"**{pct(len(b_voters))}** ({len(b_voters)})\n{_voter_list(b_voters)}", inline=False)
    if poll.get("daily"):
        embed.set_footer(text=f"Daily WYR {poll['daily']}")
    return embed


class WyrView(discord.ui.View):
    """Persistent buttons: the custom ids stay the same, so they still work after a restart."""

    def __init__(self, manager: "WyrManager"):
        super().__init__(timeout=None)
        self.manager = manager

    @discord.ui.button(label="A", emoji="🅰️", style=discord.ButtonStyle.primary, custom_id="wyr:vote:a")
    async def vote_a(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.manager.record_vote(interaction, VOTE_A)

    @discord.ui.button(label="B", emoji="🅱️", style=discord.ButtonStyle.danger, custom_id="wyr:vote:b")
    async def vote_b(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.manager.record_vote(interaction, VOTE_B)


class WyrManager:
    def __init__(self, bot: commands.Bot, data_dir: Path, tz, daily_channel_id: int):
        self.bot = bot
        self.tz = tz
        self.daily_channel_id = daily_channel_id
        self.store = WyrStore(data_dir)
        self.close_tasks: dict[str, asyncio.Task] = {}
        self.daily_task: Optional[asyncio.Task] = None
        self.started = False
        logger.info(
            "Would-you-rather: %d bank questions, %d user-added.",
            len(self.store.bank), len(self.store.user_questions),
        )

    # ---------- polls ----------
    async def post_poll(self, send, daily_date: Optional[str] = None) -> Optional[discord.Message]:
        """Pick a question and post it with `send` (a coroutine returning the sent message)."""
        duration = DAILY_VOTE_DURATION if daily_date else MANUAL_VOTE_DURATION
        async with self.store.lock:
            question = self.store.pick_locked()
            if question is None:
                return None
            poll = {
                "a": question["a"],
                "b": question["b"],
                "ends_at": (datetime.now(self.tz) + duration).isoformat(),
                "votes": {},
                "daily": daily_date,
            }
            message = await send(embed=_poll_embed(poll), view=WyrView(self))
            poll["channel_id"] = message.channel.id
            self.store.polls[str(message.id)] = poll
            await self.store.save_locked()
        self._schedule_close(str(message.id), poll)
        return message

    async def record_vote(self, interaction: discord.Interaction, choice: str):
        message_id = str(interaction.message.id)
        async with self.store.lock:
            poll = self.store.polls.get(message_id)
            if poll is None:
                await interaction.response.send_message("This vote is already closed.", ephemeral=True)
                return
            previous = poll["votes"].get(str(interaction.user.id))
            poll["votes"][str(interaction.user.id)] = choice
            await self.store.save_locked()
            embed = _poll_embed(poll)

        picked = poll["a"] if choice == VOTE_A else poll["b"]
        letter = "🅰️" if choice == VOTE_A else "🅱️"
        verb = "Switched to" if previous and previous != choice else "You picked"
        await interaction.response.send_message(f"{verb} {letter} **{picked}**. Your secret is safe… until the reveal.", ephemeral=True)
        try:
            await interaction.message.edit(embed=embed)
        except discord.HTTPException as exc:
            logger.warning("Could not update vote count: %s", exc)

    def _schedule_close(self, message_id: str, poll: dict):
        existing = self.close_tasks.get(message_id)
        if existing and not existing.done():
            return
        self.close_tasks[message_id] = asyncio.create_task(self._close_later(message_id, poll))

    async def _close_later(self, message_id: str, poll: dict):
        delay = (datetime.fromisoformat(poll["ends_at"]) - datetime.now(self.tz)).total_seconds()
        if delay > 0:
            await asyncio.sleep(delay)
        await self.close_poll(message_id)

    async def close_poll(self, message_id: str):
        async with self.store.lock:
            poll = self.store.polls.pop(message_id, None)
            if poll is None:
                return
            await self.store.save_locked()
        self.close_tasks.pop(message_id, None)
        try:
            channel = self.bot.get_channel(poll["channel_id"]) or await self.bot.fetch_channel(poll["channel_id"])
            message = await channel.fetch_message(int(message_id))
            await message.edit(embed=_result_embed(poll), view=None)
        except discord.HTTPException as exc:
            logger.warning("Could not reveal would-you-rather results for %s: %s", message_id, exc)

    # ---------- daily post ----------
    async def daily_loop(self):
        await self.bot.wait_until_ready()
        logger.info("Daily would-you-rather loop started (channel %s, %s).", self.daily_channel_id, DAILY_POST_TIME)
        warned_for: Optional[str] = None
        while not self.bot.is_closed():
            try:
                now = datetime.now(self.tz)
                today = now.date().isoformat()
                start = datetime.combine(now.date(), DAILY_POST_TIME, tzinfo=self.tz)
                if start <= now < start + DAILY_POST_WINDOW and self.store.last_daily != today:
                    channel = self.bot.get_channel(self.daily_channel_id)
                    if channel is None:
                        try:
                            channel = await self.bot.fetch_channel(self.daily_channel_id)
                        except discord.HTTPException as exc:
                            channel = None
                            if warned_for != today:
                                print(f"⚠️ Daily WYR channel {self.daily_channel_id} not reachable: {exc}")
                                warned_for = today
                    if channel is not None:
                        message = await self.post_poll(channel.send, daily_date=today)
                        if message is not None:
                            async with self.store.lock:
                                self.store.last_daily = today
                                await self.store.save_locked()
                            print(f"✅ Posted daily would-you-rather in #{getattr(channel, 'name', channel.id)}.")
            except Exception as exc:
                print(f"❌ Error in daily would-you-rather loop: {exc}")
            await asyncio.sleep(60)

    # ---------- startup ----------
    async def on_ready(self):
        if self.started:
            return
        self.started = True
        self.bot.add_view(WyrView(self))
        for message_id, poll in list(self.store.polls.items()):
            self._schedule_close(message_id, poll)
        if self.store.polls:
            logger.info("Resumed %d open would-you-rather polls.", len(self.store.polls))
        try:
            channel = self.bot.get_channel(self.daily_channel_id) or await self.bot.fetch_channel(self.daily_channel_id)
            guild = getattr(getattr(channel, "guild", None), "name", "?")
            print(f"✅ Daily WYR channel: #{getattr(channel, 'name', channel.id)} in {guild}")
        except discord.HTTPException as exc:
            print(f"⚠️ Daily WYR channel {self.daily_channel_id} not reachable: {exc}")
        self.daily_task = asyncio.create_task(self.daily_loop())


def setup(bot: commands.Bot, data_dir: Path, tz, daily_channel_id: int) -> WyrManager:
    manager = WyrManager(bot, data_dir, tz, daily_channel_id)
    bot.add_listener(manager.on_ready, "on_ready")

    @bot.tree.command(name="wyr", description="Would you rather… (votes are revealed after 15 minutes)")
    async def wyr_command(interaction: discord.Interaction):
        async def send(**kwargs):
            await interaction.response.send_message(**kwargs)
            return await interaction.original_response()

        message = await manager.post_poll(send)
        if message is None:
            await interaction.response.send_message("I'm out of questions. Add some with /add-wyr.", ephemeral=True)

    @bot.tree.command(name="add-wyr", description="Add your own would-you-rather question")
    @app_commands.describe(option_a="Would you rather… (first option)", option_b="…or (second option)")
    async def add_wyr_command(interaction: discord.Interaction, option_a: str, option_b: str):
        a = " ".join(option_a.split()).rstrip("?").strip()
        b = " ".join(option_b.split()).rstrip("?").strip()
        if not a or not b:
            await interaction.response.send_message("Both options need some text.", ephemeral=True)
            return
        if len(a) > MAX_OPTION_LENGTH or len(b) > MAX_OPTION_LENGTH:
            await interaction.response.send_message(f"Keep each option under {MAX_OPTION_LENGTH} characters.", ephemeral=True)
            return
        key = _question_key(a, b)
        async with manager.store.lock:
            if any(_question_key(q["a"], q["b"]) in (key, _question_key(b, a)) for q in manager.store.all_questions()):
                await interaction.response.send_message("That one's already in the pile.", ephemeral=True)
                return
            manager.store.user_questions.append({"a": a, "b": b, "added_by": interaction.user.id})
            count = len(manager.store.all_questions())
            await manager.store.save_locked()
        await interaction.response.send_message(
            f"{interaction.user.mention} added a new would-you-rather (#{count}):\n🅰️ **{a}**\n*— or —*\n🅱️ **{b}**"
        )

    return manager
