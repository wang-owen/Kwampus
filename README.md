# Kwampus

A Discord bot for Secret Santa gift exchanges. Members opt in, and the server owner schedules the event and DMs everyone their match. Each santa can keep a wishlist that their own santa can open from their match DM.

Wishlists are stored in SQLite at `kwampus.db` (set `DATABASE_PATH` to change it).

## Commands

| Command | Description |
|---------|-------------|
| `!join`, `!leave` | Join or leave Secret Santa |
| `!list` | List participants |
| `!setdate <mm/dd/yyyy/hh/mm> <timezone> <location>` | Schedule the event (owner only) |
| `!generate` | Assign pairs and DM everyone their match, with a button to view their wishlist (owner only) |
| `!wishlist` | Show your wishlist (DM only) |
| `!wishlist add <item>` | Add gift ideas, one per line (DM only) |
| `!wishlist remove <number>`, `!wishlist clear` | Remove one item or all of them (DM only) |
| `!ping`, `!pong` | Check the bot is responding |
