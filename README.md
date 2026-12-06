# Kwampus

A Discord bot for organizing Secret Santa gift exchanges within a server. Members can opt in or out, and the server owner can schedule an event and randomly assign gift-giving pairings via DM.

## Setup

**Prerequisites**: Python 3.15+, a Discord bot token with the **Server Members** and **Message Content** privileged intents enabled (Developer Portal → Bot). The guild scheduled events intent is not privileged and is enabled in code.

**Inviting the bot**: In the Developer Portal → OAuth2 → URL Generator, select the `bot` scope with permissions integer `17601044483072` (View Channels, Send Messages, Read Message History, Manage Roles, Manage Events, Create Events), or use:

```
https://discord.com/oauth2/authorize?client_id=YOUR_CLIENT_ID&scope=bot&permissions=17601044483072
```

The bot's role must be above the "Secret Santa" role in the server's role list.

1. Clone the repo and install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Create a `.env` file in the project root:
   ```
   TOKEN=your_discord_bot_token_here
   ```

3. Run the bot:
   ```bash
   python main.py
   ```

> **Note**: Never commit your `.env` file or share your bot token publicly.

## Commands

| Command | Description | Who can use |
|---------|-------------|-------------|
| `!join` | Opt into Secret Santa (assigns the "Secret Santa" role) | Anyone |
| `!leave` | Opt out of Secret Santa (removes the "Secret Santa" role) | Anyone |
| `!list` | Show all current Secret Santa participants | Anyone |
| `!setdate <mm/dd/yyyy/hh/mm> <location>` | Schedule a Secret Santa event at the given date and location | Server owner only |
| `!generate` | Randomly assign pairings and notify each participant via DM | Server owner only |
| `!ping` | Check if the bot is responsive | Anyone |

### Example usage

```
!setdate 12/24/2025/18/00 123 Main St, Springfield
!generate
```

`!generate` shuffles all enrolled participants and sends each one a private DM revealing who they are gifting to. If any participant has DMs disabled, the generation is aborted and the server is notified.
