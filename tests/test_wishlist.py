import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from discord.ext import commands

from bot import Kwampus
from cogs.wishlist import DM_ONLY_MESSAGE, EMPTY_MESSAGE, ViewWishlistButton, Wishlist
from tests.test_secret_santa import make_ctx, sent
from wishlist import MAX_ITEM_LENGTH, MAX_ITEMS, WishlistStore, format_wishlist

USER_ID = 42
OTHER_ID = 43


class WishlistStoreTest(unittest.TestCase):
    def setUp(self):
        self.store = WishlistStore(":memory:")
        self.addCleanup(self.store.close)

    def test_add_keeps_order_and_skips_blanks(self):
        self.assertEqual(self.store.add(USER_ID, ["  Socks ", "", "   ", "Book"]), 2)
        self.store.add(USER_ID, ["Mug"])
        self.assertEqual(self.store.items(USER_ID), ["Socks", "Book", "Mug"])

    def test_lists_are_per_user(self):
        self.store.add(USER_ID, ["Socks"])
        self.store.add(OTHER_ID, ["Book"])
        self.assertEqual(self.store.items(USER_ID), ["Socks"])
        self.assertEqual(self.store.items(OTHER_ID), ["Book"])

    def test_remove_by_position(self):
        self.store.add(USER_ID, ["a", "b", "c"])
        self.assertEqual(self.store.remove(USER_ID, 2), "b")
        self.assertEqual(self.store.items(USER_ID), ["a", "c"])
        for position in (0, 3, -1):
            with self.subTest(position=position):
                with self.assertRaises(ValueError):
                    self.store.remove(USER_ID, position)

    def test_cannot_remove_another_users_item(self):
        self.store.add(OTHER_ID, ["Book"])
        with self.assertRaises(ValueError):
            self.store.remove(USER_ID, 1)
        self.assertEqual(self.store.items(OTHER_ID), ["Book"])

    def test_clear(self):
        self.store.add(USER_ID, ["a", "b"])
        self.store.add(OTHER_ID, ["c"])
        self.assertEqual(self.store.clear(USER_ID), 2)
        self.assertEqual(self.store.items(USER_ID), [])
        self.assertEqual(self.store.items(OTHER_ID), ["c"])
        self.assertEqual(self.store.clear(USER_ID), 0)

    def test_item_too_long_adds_nothing(self):
        with self.assertRaises(ValueError):
            self.store.add(USER_ID, ["ok", "x" * (MAX_ITEM_LENGTH + 1)])
        self.assertEqual(self.store.items(USER_ID), [])
        self.store.add(USER_ID, ["x" * MAX_ITEM_LENGTH])

    def test_too_many_items_adds_nothing(self):
        self.store.add(USER_ID, [str(i) for i in range(MAX_ITEMS - 1)])
        with self.assertRaises(ValueError):
            self.store.add(USER_ID, ["one", "two"])
        self.assertEqual(len(self.store.items(USER_ID)), MAX_ITEMS - 1)
        self.store.add(USER_ID, ["last"])
        self.assertEqual(len(self.store.items(USER_ID)), MAX_ITEMS)

    def test_persists_across_connections(self):
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "test.db")
            store = WishlistStore(path)
            store.add(USER_ID, ["Socks"])
            store.close()
            store = WishlistStore(path)
            self.assertEqual(store.items(USER_ID), ["Socks"])
            store.close()


class FormatWishlistTest(unittest.TestCase):
    def test_numbers_items(self):
        self.assertEqual(format_wishlist("T", ["a", "b"]), ["T", "1. a", "2. b"])

    def test_escapes_markdown_and_mentions(self):
        _, line = format_wishlist("T", ["**big** @everyone <@123456789012345678>"])
        self.assertNotIn("**big**", line)
        self.assertNotIn("@everyone", line)
        self.assertNotIn("<@123456789012345678>", line)


class WishlistCommandsTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Kwampus()
        self.addCleanup(self.bot.wishlists.close)
        self.cog = Wishlist(self.bot)
        await self.bot.add_cog(self.cog)

    async def call(self, command, *args, in_guild=False, **kwargs):
        ctx = make_ctx(command, author_id=USER_ID, in_guild=in_guild)
        try:
            if await command.can_run(ctx):
                await command(ctx, *args, **kwargs)
        except commands.CommandError as error:
            await self.bot.on_command_error(ctx, error)
        return sent(ctx)

    async def test_commands_are_dm_only(self):
        for command in self.cog.walk_commands():
            with self.subTest(command=command.qualified_name):
                self.assertEqual(await self.call(command, in_guild=True), DM_ONLY_MESSAGE)

    async def test_empty_list(self):
        self.assertEqual(await self.call(self.cog.wishlist), EMPTY_MESSAGE)

    async def test_add_one_per_line_then_show(self):
        message = await self.call(self.cog.wishlist_add, item="Socks\n\nBook")
        self.assertIn("Added 2 items", message)
        self.assertIn("1. Socks\n2. Book", message)
        self.assertEqual(self.bot.wishlists.items(USER_ID), ["Socks", "Book"])
        self.assertIn("2. Book", await self.call(self.cog.wishlist))

    async def test_add_errors_are_explained(self):
        message = await self.call(self.cog.wishlist_add, item="x" * (MAX_ITEM_LENGTH + 1))
        self.assertIn(f"{MAX_ITEM_LENGTH} characters", message)
        self.assertEqual(await self.call(self.cog.wishlist_add, item="  "), "There was nothing to add.")

    async def test_remove(self):
        self.bot.wishlists.add(USER_ID, ["Socks", "Book"])
        self.assertIn("Removed: Socks", await self.call(self.cog.wishlist_remove, 1))
        self.assertEqual(self.bot.wishlists.items(USER_ID), ["Book"])
        self.assertIn("no item with that number", await self.call(self.cog.wishlist_remove, 5))

    async def test_clear(self):
        self.bot.wishlists.add(USER_ID, ["Socks"])
        self.assertIn("now empty", await self.call(self.cog.wishlist_clear))
        self.assertIn("already empty", await self.call(self.cog.wishlist_clear))


class ViewWishlistButtonTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.bot = Kwampus()
        self.addCleanup(self.bot.wishlists.close)

    async def click(self, custom_id, user=None):
        match = ViewWishlistButton.__discord_ui_compiled_template__.fullmatch(custom_id)
        interaction = MagicMock()
        interaction.client = self.bot
        interaction.response.send_message = AsyncMock()
        interaction.followup.send = AsyncMock()
        button = await ViewWishlistButton.from_custom_id(interaction, MagicMock(), match)
        with patch.object(self.bot, "get_user", return_value=user):
            await button.callback(interaction)
        calls = interaction.response.send_message.await_args_list
        calls += interaction.followup.send.await_args_list
        return [call.args[0] for call in calls]

    async def test_custom_id_round_trips(self):
        self.assertEqual(ViewWishlistButton(USER_ID).custom_id, f"wishlist:{USER_ID}")
        self.assertIsNone(
            ViewWishlistButton.__discord_ui_compiled_template__.fullmatch("wishlist:x")
        )

    async def test_shows_list(self):
        self.bot.wishlists.add(USER_ID, ["Socks", "Book"])
        self.bot.wishlists.add(OTHER_ID, ["Secret"])
        user = SimpleNamespace(display_name="Elf_1")
        [message] = await self.click(f"wishlist:{USER_ID}", user)
        self.assertIn("Elf\\_1", message)
        self.assertIn("1. Socks\n2. Book", message)
        self.assertNotIn("Secret", message)

    async def test_empty_list(self):
        [message] = await self.click(f"wishlist:{USER_ID}")
        self.assertIn("hasn't added anything yet", message)

    async def test_shows_latest_changes(self):
        self.bot.wishlists.add(USER_ID, ["Socks"])
        await self.click(f"wishlist:{USER_ID}")
        self.bot.wishlists.add(USER_ID, ["Book"])
        [message] = await self.click(f"wishlist:{USER_ID}")
        self.assertIn("2. Book", message)

    async def test_long_list_is_split(self):
        self.bot.wishlists.add(USER_ID, ["x" * MAX_ITEM_LENGTH] * MAX_ITEMS)
        messages = await self.click(f"wishlist:{USER_ID}")
        self.assertGreater(len(messages), 1)
        for message in messages:
            self.assertLessEqual(len(message), 2000)


if __name__ == "__main__":
    unittest.main()
