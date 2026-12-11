import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import discord
from discord.ext import commands

from bot import Kwampus
from cogs import secret_santa
from cogs.secret_santa import SecretSanta

OWNER_ID = 1
GUILD_NAME = "North Pole"


def http_error():
    return discord.HTTPException(MagicMock(status=403, reason="Forbidden"), "error")


def make_ctx(command=None, author_id=OWNER_ID, in_guild=True):
    ctx = MagicMock()
    ctx.send = AsyncMock()
    ctx.prefix = "!"
    ctx.command = command
    ctx.cog = command.cog if command is not None else None
    ctx.author.id = author_id
    ctx.bot.can_run = AsyncMock(return_value=True)  # no global checks
    if in_guild:
        ctx.guild.owner_id = OWNER_ID
        ctx.guild.name = GUILD_NAME
    else:
        ctx.guild = None
    return ctx


def sent(ctx):
    return "\n".join(call.args[0] for call in ctx.send.await_args_list)


async def make_cog(bot):
    """Commands are only bound to the cog once it is added to a bot."""
    cog = SecretSanta(bot)
    await bot.add_cog(cog)
    return cog


async def invoke(bot, command, ctx):
    """Run checks then the command, routing errors like discord.py does."""
    try:
        if await command.can_run(ctx):
            await command(ctx)
    except commands.CommandError as error:
        await bot.on_command_error(ctx, error)


class BotSetupTest(unittest.IsolatedAsyncioTestCase):
    async def test_extensions_load_all_commands(self):
        bot = Kwampus()
        await bot.setup_hook()
        self.assertEqual(
            sorted(c.name for c in bot.commands),
            [
                "generate",
                "help",
                "join",
                "leave",
                "list",
                "ping",
                "pong",
                "setdate",
                "wishlist",
            ],
        )


class GenerateTest(unittest.IsolatedAsyncioTestCase):
    def make_santas(self, n):
        return [
            SimpleNamespace(id=100 + i, name=f"user{i}", display_name=f"User {i}")
            for i in range(n)
        ]

    async def run_generate(self, santas, author_id=OWNER_ID, failing_probe=(), failing_send=()):
        """failing_probe/failing_send: ids whose first/second DM fails."""

        dms = {}

        async def create_dm(santa):
            dm = MagicMock()
            calls = 0

            async def send(content, **kwargs):
                nonlocal calls
                calls += 1
                if (calls == 1 and santa.id in failing_probe) or (
                    calls == 2 and santa.id in failing_send
                ):
                    raise http_error()

            dm.send = AsyncMock(side_effect=send)
            dms[santa.id] = dm
            return dm

        bot = Kwampus()
        bot.create_dm = AsyncMock(side_effect=create_dm)
        cog = await make_cog(bot)
        ctx = make_ctx(cog.generate, author_id=author_id)
        with patch.object(secret_santa, "get_santas", return_value=santas):
            await invoke(bot, cog.generate, ctx)
        return sent(ctx), dms

    def dm_texts(self, dm):
        return [call.args[0] for call in dm.send.await_args_list]

    async def test_success_sends_everyone_an_assignment(self):
        santas = self.make_santas(5)
        channel, dms = await self.run_generate(santas)
        self.assertIn("Assignments sent", channel)
        receivers = []
        for santa in santas:
            texts = self.dm_texts(dms[santa.id])
            self.assertEqual(len(texts), 2)
            self.assertNotIn(santa.display_name, texts[1])
            self.assertIn(GUILD_NAME, texts[1])
            receiver = next(s for s in santas if f"**{s.display_name}**" in texts[1])
            receivers.append(receiver.id)
            view = dms[santa.id].send.await_args_list[1].kwargs["view"]
            self.assertEqual(
                [item.custom_id for item in view.children], [f"wishlist:{receiver.id}"]
            )
        self.assertCountEqual(receivers, [s.id for s in santas])

    async def test_probe_failure_stops_before_assignments(self):
        santas = self.make_santas(4)
        channel, dms = await self.run_generate(santas, failing_probe={santas[2].id})
        self.assertIn(f"<@{santas[2].id}>", channel)
        self.assertNotIn("complete", channel)
        for dm in dms.values():
            self.assertFalse(any("gift for" in t for t in self.dm_texts(dm)))

    async def test_assignment_failure_is_reported(self):
        santas = self.make_santas(4)
        channel, dms = await self.run_generate(santas, failing_send={santas[1].id})
        self.assertIn("couldn't send assignments", channel)
        self.assertIn(f"<@{santas[1].id}>", channel)
        self.assertNotIn(f"<@{santas[0].id}>", channel)
        self.assertNotIn("complete!", channel)
        for santa in santas:
            self.assertEqual(len(self.dm_texts(dms[santa.id])), 2)

    async def test_requires_two_santas(self):
        for santas in ([], self.make_santas(1)):
            channel, dms = await self.run_generate(santas)
            self.assertIn("At least 2 santas", channel)
            self.assertEqual(dms, {})

    async def test_owner_only(self):
        channel, dms = await self.run_generate(self.make_santas(3), author_id=2)
        self.assertEqual(channel, "Only the server owner can generate assignments.")
        self.assertEqual(dms, {})


class ChecksTest(unittest.IsolatedAsyncioTestCase):
    async def test_server_commands_reject_dms(self):
        bot = Kwampus()
        cog = await make_cog(bot)
        for command in cog.get_commands():
            with self.subTest(command=command.name):
                ctx = make_ctx(command, in_guild=False)
                with self.assertRaises(commands.NoPrivateMessage):
                    await command.can_run(ctx)
                await invoke(bot, command, ctx)
                self.assertEqual(sent(ctx), "This command can only be used in a server.")

    async def test_setdate_is_owner_only(self):
        bot = Kwampus()
        cog = await make_cog(bot)
        ctx = make_ctx(cog.setdate, author_id=2)
        await invoke(bot, cog.setdate, ctx)
        self.assertEqual(sent(ctx), "Only the server owner can set the date.")


class SetDateTest(unittest.IsolatedAsyncioTestCase):
    async def run_setdate(self, date="12/25/2999/18/00", create_error=None):
        bot = Kwampus()
        cog = await make_cog(bot)
        ctx = make_ctx(cog.setdate)
        ctx.guild.create_scheduled_event = AsyncMock(side_effect=create_error)
        await cog.setdate(ctx, date, "ET", location="@everyone party")
        return sent(ctx)

    async def test_non_numeric_date_is_explained(self):
        message = await self.run_setdate(date="12/xx/2999/18/00")
        self.assertIn("each part must be a number", message)
        self.assertNotIn("invalid literal", message)

    async def test_missing_permission_is_explained(self):
        error = discord.Forbidden(MagicMock(status=403, reason="Forbidden"), "error")
        message = await self.run_setdate(create_error=error)
        self.assertEqual(message, "I need the Manage Events permission to schedule the event.")

    async def test_rejected_event_hides_raw_error(self):
        message = await self.run_setdate(create_error=http_error())
        self.assertIn("Couldn't create the event", message)
        self.assertNotIn("403", message)

    async def test_success(self):
        message = await self.run_setdate()
        self.assertIn("Secret Santa is on", message)


class AllowedMentionsTest(unittest.TestCase):
    def test_never_pings_everyone_or_roles(self):
        mentions = Kwampus().allowed_mentions
        self.assertFalse(mentions.everyone)
        self.assertFalse(mentions.roles)
        self.assertTrue(mentions.users)


class CommandErrorTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Kwampus()
        self.cog = await make_cog(self.bot)

    async def test_missing_argument_shows_usage(self):
        ctx = make_ctx(self.cog.setdate)
        error = commands.MissingRequiredArgument(self.cog.setdate.clean_params["location"])
        await self.bot.on_command_error(ctx, error)
        message = sent(ctx)
        self.assertIn("location", message)
        self.assertIn("!setdate <date> <timezone> <location>", message)

    async def test_unexpected_error_is_reported_and_logged(self):
        ctx = make_ctx(self.cog.generate)
        ctx.cog = None
        error = commands.CommandInvokeError(RuntimeError("boom"))
        with self.assertLogs("discord.ext.commands.bot", level="ERROR"):
            await self.bot.on_command_error(ctx, error)
        self.assertIn("Something went wrong", sent(ctx))

    async def test_concurrent_run_is_explained(self):
        ctx = make_ctx(self.cog.generate)
        error = commands.MaxConcurrencyReached(1, commands.BucketType.guild)
        await self.bot.on_command_error(ctx, error)
        self.assertIn("already running", sent(ctx))

    async def test_unknown_command_is_ignored(self):
        ctx = make_ctx()
        await self.bot.on_command_error(ctx, commands.CommandNotFound())
        ctx.send.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
