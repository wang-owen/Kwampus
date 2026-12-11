"""Secret Santa commands (server only)."""

from collections.abc import Sequence
from contextlib import suppress
from datetime import datetime, timedelta

import discord
from discord.ext import commands
from discord.utils import escape_markdown

from cogs.wishlist import wishlist_view
from santa import assign_pairs, parse_timezone, split_message

ROLE_NAME = "Secret Santa"
ROLE_PERMISSION_ERROR = (
    f'I can\'t manage the "{ROLE_NAME}" role. Make sure I have Manage Roles '
    "and my role is above it."
)
WISHLIST_HINT = "-# Stuck for ideas? Peek at their wishlist below."


def require_guild(ctx: commands.Context) -> discord.Guild:
    if ctx.guild is None:
        raise commands.NoPrivateMessage()
    return ctx.guild


def server_owner_only(message: str):
    async def predicate(ctx: commands.Context) -> bool:
        if ctx.author.id != require_guild(ctx).owner_id:
            raise commands.CheckFailure(message)
        return True

    return commands.check(predicate)


def get_santas(guild: discord.Guild) -> list[discord.Member]:
    role = discord.utils.get(guild.roles, name=ROLE_NAME)
    return role.members if role is not None else []


async def send_lines(ctx: commands.Context, lines: Sequence[str]):
    for message in split_message(lines):
        await ctx.send(message)


class SecretSanta(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def cog_check(self, ctx: commands.Context) -> bool:
        require_guild(ctx)
        return True

    @commands.command()
    async def join(self, ctx: commands.Context):
        """Join Secret Santa"""

        guild = require_guild(ctx)
        role = discord.utils.get(guild.roles, name=ROLE_NAME)
        if role is None:
            print(f'"{ROLE_NAME}" role does not exist. Creating role...')
            try:
                role = await guild.create_role(
                    name=ROLE_NAME, colour=discord.Colour.magenta(), mentionable=True
                )
            except discord.Forbidden:
                await ctx.send(ROLE_PERMISSION_ERROR)
                return

        author = ctx.author
        if not isinstance(author, discord.Member):
            print("ERROR: Invalid author")
            return
        if role in author.roles:
            await ctx.send("You've already joined Secret Santa.")
            return
        try:
            await author.add_roles(role)
        except discord.Forbidden:
            await ctx.send(ROLE_PERMISSION_ERROR)
        else:
            await ctx.send(
                f"🎅 <@{author.id}> joined Secret Santa! "
                "Add gift ideas with `!wishlist add` in a DM with me."
            )

    @commands.command()
    async def leave(self, ctx: commands.Context):
        """Leave Secret Santa"""

        guild = require_guild(ctx)
        role = discord.utils.get(guild.roles, name=ROLE_NAME)

        author = ctx.author
        if not isinstance(author, discord.Member):
            print("ERROR: Invalid author")
            return
        if role is None or role not in author.roles:
            await ctx.send("You haven't joined Secret Santa.")
            return
        try:
            await author.remove_roles(role)
        except discord.Forbidden:
            await ctx.send(ROLE_PERMISSION_ERROR)
        else:
            await ctx.send(f"<@{author.id}> left Secret Santa.")

    @commands.command()
    @server_owner_only("Only the server owner can set the date.")
    async def setdate(
        self, ctx: commands.Context, date: str, timezone: str, *, location: str
    ):
        """Schedule the Secret Santa event"""

        guild = require_guild(ctx)

        try:
            tz = parse_timezone(timezone)
        except ValueError as e:
            await ctx.send(
                f"{e}. Use an abbreviation like ET, CT, MT, PT, or UTC, "
                "or a full name like Europe/London."
            )
            return

        try:
            # mm/dd/yyyy/hh/mm
            try:
                date_parts = [int(part) for part in date.split("/")]
            except ValueError:
                raise ValueError("each part must be a number") from None
            if len(date_parts) != 5:
                raise ValueError("expected 5 parts")

            if not (1 <= date_parts[0] <= 12):
                raise ValueError("month must be between 1 and 12")
            if not (1 <= date_parts[1] <= 31):
                raise ValueError("day must be between 1 and 31")
            if not (0 <= date_parts[3] < 24):
                raise ValueError("hour must be between 0 and 23")
            if not (0 <= date_parts[4] < 60):
                raise ValueError("minute must be between 0 and 59")

            scheduled_time = datetime(
                year=date_parts[2],
                month=date_parts[0],
                day=date_parts[1],
                hour=date_parts[3],
                minute=date_parts[4],
                tzinfo=tz,
            )

        except ValueError as e:
            await ctx.send(
                f"Invalid date: {e}. Use mm/dd/yyyy/hh/mm, e.g. 12/25/2027/18/00."
            )
            return

        if scheduled_time <= datetime.now(tz):
            await ctx.send("The date must be in the future.")
            return

        try:
            event = await guild.create_scheduled_event(
                name="Secret Santa",
                description="🎄 Get ready to exchange gifts with your fellow santas!",
                start_time=scheduled_time,
                end_time=scheduled_time + timedelta(hours=2),
                privacy_level=discord.PrivacyLevel.guild_only,
                entity_type=discord.EntityType.external,
                location=location,
            )
        except discord.Forbidden:
            await ctx.send("I need the Manage Events permission to schedule the event.")
            return
        except discord.HTTPException:
            await ctx.send(
                "Couldn't create the event. Check the location is 100 characters "
                "or fewer."
            )
            return

        # Discord shows these timestamps in each reader's own timezone
        timestamp = int(scheduled_time.timestamp())
        await ctx.send(
            f"🎄 Secret Santa is on <t:{timestamp}:F> (<t:{timestamp}:R>) "
            f"at **{escape_markdown(location)}**!\n{event.url}"
        )

    @commands.command(name="list")
    async def list_santas(self, ctx: commands.Context):
        """List Secret Santa participants"""

        santas = get_santas(require_guild(ctx))
        if santas:
            lines = ["## 🎅 Secret Santa List"]
            for santa in santas:
                lines.append(
                    f"* {escape_markdown(santa.display_name)} (@{escape_markdown(santa.name)})"
                )
            count = len(santas)
            lines.append(f"-# {count} santa{'' if count == 1 else 's'} in total")
            await send_lines(ctx, lines)
        else:
            await ctx.send("No one has joined Secret Santa yet. Use `!join` to join.")

    @commands.command()
    @server_owner_only("Only the server owner can generate assignments.")
    @commands.max_concurrency(1, per=commands.BucketType.guild)
    async def generate(self, ctx: commands.Context):
        """Assign Secret Santas and DM everyone their match"""

        guild = require_guild(ctx)
        # Members may share several servers with the bot, so name this one
        server = escape_markdown(guild.name)
        santas = get_santas(guild)
        if len(santas) < 2:
            await ctx.send("At least 2 santas are needed to generate assignments.")
            return

        pairs = assign_pairs(santas)
        await ctx.send(
            f"🎄 Generating assignments for {len(pairs)} santas..."
        )

        # Make sure everyone can receive DMs before sending any assignments
        can_send = []
        cannot_send = []
        for santa, assigned_to in pairs:
            try:
                dm = await self.bot.create_dm(santa)
                await dm.send(
                    f"🎄 Generating Secret Santa assignments in {server}..."
                )
            except discord.HTTPException:
                cannot_send.append(santa)
            else:
                can_send.append((santa, dm, assigned_to))

        if cannot_send:
            for _, dm, _ in can_send:
                with suppress(discord.HTTPException):
                    await dm.send(
                        f"Generation in {server} has stopped because some santas "
                        "have DMs off."
                    )
            lines = ["I can't DM these santas, so generation has stopped:"]
            lines += [f"* <@{user.id}>" for user in cannot_send]
            lines.append("Enable DMs from server members, then run `!generate` again.")
            await send_lines(ctx, lines)
            return

        # Can still fail, e.g. if someone blocked the bot since the check
        failed = []
        for santa, dm, assigned_to in can_send:
            try:
                await dm.send(
                    "## 🎁 Your Secret Santa match\n"
                    f"You're getting a gift for **{escape_markdown(assigned_to.display_name)}** "
                    f"(@{escape_markdown(assigned_to.name)}) in {server}!\n{WISHLIST_HINT}",
                    view=wishlist_view(assigned_to.id),
                )
            except discord.HTTPException:
                failed.append(santa)

        if failed:
            lines = [
                "Generation finished, but I couldn't send assignments to these santas:"
            ]
            lines += [f"* <@{user.id}>" for user in failed]
            lines.append(
                "Everyone else has theirs. Running `!generate` again will reshuffle "
                "and resend everyone's assignments."
            )
            await send_lines(ctx, lines)
        else:
            await ctx.send(
                "## 🎄 Assignments sent! Check your DMs."
            )


async def setup(bot: commands.Bot):
    await bot.add_cog(SecretSanta(bot))
