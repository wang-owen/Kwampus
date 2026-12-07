# Kwampus

A Discord bot for Secret Santa gift exchanges. Members opt in, and the server owner schedules the event and DMs everyone their match.

## Setup

Requires Python 3.15+.

1. In the Discord Developer Portal, enable the bot's **Server Members** and **Message Content** intents.
2. Invite the bot (View Channels, Send Messages, Read Message History, Manage Roles, Manage Events, Create Events):
   ```
   https://discord.com/oauth2/authorize?client_id=YOUR_CLIENT_ID&scope=bot&permissions=17601044483072
   ```
   Its role must be above the "Secret Santa" role.
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Create `.env` (never commit it):
   ```
   TOKEN=your_discord_bot_token_here
   ```
5. Run:
   ```bash
   python main.py
   ```

Run tests with `python -m unittest`.

## Commands

| Command | Description |
|---------|-------------|
| `!join`, `!leave` | Join or leave Secret Santa |
| `!list` | List participants |
| `!setdate <mm/dd/yyyy/hh/mm> <timezone> <location>` | Schedule the event (owner only) |
| `!generate` | Assign pairs and DM everyone their match (owner only) |
| `!ping`, `!pong` | Check the bot is responding |

`<timezone>` is ET, CT, MT, PT, AKT, HT, UTC, or an IANA name like `Europe/London`. Daylight saving is handled automatically.

```
!setdate 12/24/2026/18/00 ET 123 Main St, Springfield
```

If anyone has DMs disabled, `!generate` stops before sending any assignments.

## Structure

```
main.py               entry point
bot.py                bot setup and error handling
santa.py              pairing, timezone, and message helpers
cogs/general.py       !ping, !pong
cogs/secret_santa.py  Secret Santa commands
tests/
```
