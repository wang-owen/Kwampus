"""Commands that also work in DMs."""

from discord.ext import commands


class General(commands.Cog):
    @commands.command()
    async def ping(self, ctx: commands.Context):
        await ctx.send("pong")

    @commands.command()
    async def pong(self, ctx: commands.Context):
        await ctx.send("ping")


async def setup(bot: commands.Bot):
    await bot.add_cog(General())
