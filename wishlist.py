"""Wishlist storage."""

import sqlite3
from collections.abc import Sequence

from discord.utils import escape_markdown, escape_mentions

MAX_ITEMS = 20
MAX_ITEM_LENGTH = 200


class WishlistStore:
    """One wishlist per user, shared across servers."""

    def __init__(self, path: str):
        self._path = path
        self._conn: sqlite3.Connection | None = None

    @property
    def _db(self) -> sqlite3.Connection:
        """Connect on first use, so bots that never touch wishlists open nothing."""

        if self._conn is None:
            self._conn = sqlite3.connect(self._path)
            with self._conn:
                self._conn.execute(
                    "CREATE TABLE IF NOT EXISTS wishlist_items ("
                    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                    "user_id INTEGER NOT NULL, "
                    "item TEXT NOT NULL)"
                )
                self._conn.execute(
                    "CREATE INDEX IF NOT EXISTS wishlist_items_user_id "
                    "ON wishlist_items (user_id)"
                )
        return self._conn

    def _rows(self, user_id: int) -> list[tuple[int, str]]:
        return self._db.execute(
            "SELECT id, item FROM wishlist_items WHERE user_id = ? ORDER BY id",
            (user_id,),
        ).fetchall()

    def items(self, user_id: int) -> list[str]:
        return [item for _, item in self._rows(user_id)]

    def add(self, user_id: int, items: Sequence[str]) -> int:
        """Add non-blank items, all or none. Returns how many were added."""

        items = [item.strip() for item in items if item.strip()]
        for item in items:
            if len(item) > MAX_ITEM_LENGTH:
                raise ValueError(
                    f"Each item must be {MAX_ITEM_LENGTH} characters or fewer"
                )
        if len(self._rows(user_id)) + len(items) > MAX_ITEMS:
            raise ValueError(f"A wishlist can have at most {MAX_ITEMS} items")
        with self._db:
            self._db.executemany(
                "INSERT INTO wishlist_items (user_id, item) VALUES (?, ?)",
                [(user_id, item) for item in items],
            )
        return len(items)

    def remove(self, user_id: int, position: int) -> str:
        """Remove the item at a 1-based position and return it."""

        rows = self._rows(user_id)
        if not (1 <= position <= len(rows)):
            raise ValueError("There's no item with that number")
        row_id, item = rows[position - 1]
        with self._db:
            self._db.execute("DELETE FROM wishlist_items WHERE id = ?", (row_id,))
        return item

    def clear(self, user_id: int) -> int:
        with self._db:
            cursor = self._db.execute(
                "DELETE FROM wishlist_items WHERE user_id = ?", (user_id,)
            )
        return cursor.rowcount

    def close(self):
        if self._conn is not None:
            self._conn.close()
            self._conn = None


def escape_item(item: str) -> str:
    """Stop an item from formatting text or pinging anyone."""

    return escape_mentions(escape_markdown(item))


def format_wishlist(title: str, items: Sequence[str]) -> list[str]:
    """Numbered lines for split_message."""

    return [title] + [f"{i}. {escape_item(item)}" for i, item in enumerate(items, 1)]
