"""Wishlist commands (DMs only) and the button santas use to view one."""

from collections.abc import Sequence

import discord
from discord.ext import commands
from discord.utils import escape_markdown

from santa import split_message
from wishlist import WishlistStore, escape_item, format_wishlist

DM_ONLY_MESSAGE = "🤫 DM me to edit your wishlist so your gift ideas stay private."
EMPTY_MESSAGE = "Your wishlist is empty. Add ideas with `!wishlist add <item>`."


class ViewWishlistButton(
    discord.ui.DynamicItem[discord.ui.Button],
    template=r"wishlist:(?P<user_id>[0-9]+)",
):
    """Shows a user's wishlist as it is when clicked.

    The user id lives in the custom_id, so the button keeps working after a
    restart without storing assignments.
    """

    def __init__(self, user_id: int):
        super().__init__(
            discord.ui.Button(
                label="View wishlist",
                emoji="🎁",
                style=discord.ButtonStyle.primary,
                custom_id=f"wishlist:{user_id}",
            )
        )
        self.user_id = user_id

    @classmethod
    async def from_custom_id(
        cls, interaction: discord.Interaction, item: discord.ui.Button, match, /
    ):
        return cls(int(match["user_id"]))

    async def callback(self, interaction: discord.Interaction):
        store: WishlistStore = interaction.client.wishlists
        items = store.items(self.user_id)
        user = interaction.client.get_user(self.user_id)
        name = (
            f"**{escape_markdown(user.display_name)}**"
            if user is not None
            else "Your match"
        )
        if not items:
            await interaction.response.send_message(
                f"{name} hasn't added anything yet. Check back later!"
            )
            return
        messages = split_message(format_wishlist(f"## 🎁 {name}'s wishlist", items))
        await interaction.response.send_message(messages[0])
        for message in messages[1:]:
            await interaction.followup.send(message)


def wishlist_view(user_id: int) -> discord.ui.View:
    view = discord.ui.View(timeout=None)
    view.add_item(ViewWishlistButton(user_id))
    return view


async def send_lines(ctx: commands.Context, lines: Sequence[str]):
    for message in split_message(lines):
        await ctx.send(message)


class Wishlist(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @property
    def store(self) -> WishlistStore:
        return self.bot.wishlists

    def cog_check(self, ctx: commands.Context) -> bool:
        if ctx.guild is not None:
            raise commands.CheckFailure(DM_ONLY_MESSAGE)
        return True

    async def send_own_list(self, ctx: commands.Context, title: str):
        items = self.store.items(ctx.author.id)
        if items:
            await send_lines(ctx, format_wishlist(title, items))
        else:
            await ctx.send(EMPTY_MESSAGE)

    @commands.group(invoke_without_command=True)
    async def wishlist(self, ctx: commands.Context):
        """Show your wishlist (DMs only)"""

        await self.send_own_list(ctx, "## 🎁 Your wishlist")

    @wishlist.command(name="add")
    async def wishlist_add(self, ctx: commands.Context, *, item: str):
        """Add gift ideas, one per line"""

        try:
            added = self.store.add(ctx.author.id, item.splitlines())
        except ValueError as e:
            await ctx.send(f"{e}.")
            return
        if added == 0:
            await ctx.send("There was nothing to add.")
            return
        await self.send_own_list(
            ctx, f"✅ Added {added} item{'' if added == 1 else 's'}.\n## 🎁 Your wishlist"
        )

    @wishlist.command(name="remove")
    async def wishlist_remove(self, ctx: commands.Context, number: int):
        """Remove an item by its number"""

        try:
            item = self.store.remove(ctx.author.id, number)
        except ValueError as e:
            await ctx.send(f"{e}. Use `!wishlist` to see the numbers.")
            return
        await ctx.send(f"🗑️ Removed: {escape_item(item)}")

    @wishlist.command(name="clear")
    async def wishlist_clear(self, ctx: commands.Context):
        """Remove every item"""

        removed = self.store.clear(ctx.author.id)
        if removed:
            await ctx.send("🗑️ Your wishlist is now empty.")
        else:
            await ctx.send("Your wishlist is already empty.")


async def setup(bot: commands.Bot):
    bot.add_dynamic_items(ViewWishlistButton)
    await bot.add_cog(Wishlist(bot))
