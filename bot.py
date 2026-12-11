"""Bot setup and error handling."""

import discord
from discord.ext import commands

from wishlist import WishlistStore

COMMAND_PREFIX = "!"

EXTENSIONS = ("cogs.general", "cogs.secret_santa", "cogs.wishlist")


class Kwampus(commands.Bot):
    def __init__(self, db_path: str = ":memory:"):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        # Never ping @everyone or roles, even when user input is echoed back
        allowed_mentions = discord.AllowedMentions(
            everyone=False, roles=False, users=True, replied_user=False
        )
        super().__init__(
            COMMAND_PREFIX, intents=intents, allowed_mentions=allowed_mentions
        )
        self.wishlists = WishlistStore(db_path)

    async def setup_hook(self):
        for extension in EXTENSIONS:
            await self.load_extension(extension)

    async def close(self):
        await super().close()
        self.wishlists.close()

    async def on_ready(self):
        print(f"We have logged in as {self.user}")

    async def on_command_error(
        self, ctx: commands.Context, error: commands.CommandError, /
    ):
        if isinstance(error, commands.CommandNotFound):
            return
        if isinstance(error, commands.MaxConcurrencyReached):
            await ctx.send(
                "That command is already running. Please wait for it to finish."
            )
        elif isinstance(error, commands.NoPrivateMessage):
            await ctx.send("This command can only be used in a server.")
        elif isinstance(error, commands.CheckFailure):
            await ctx.send(str(error))
        elif isinstance(error, commands.UserInputError):
            message = str(error)
            if ctx.command is not None:
                usage = (
                    f"{ctx.prefix}{ctx.command.qualified_name} {ctx.command.signature}"
                )
                message += f"\nUsage: `{usage.strip()}`"
            await ctx.send(message)
        else:
            await ctx.send("Something went wrong running that command.")
            # Logs the traceback
            await super().on_command_error(ctx, error)
