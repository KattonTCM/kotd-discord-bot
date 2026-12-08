# KOTD Discord Bot

A Discord bot that hosts a Reddit datascraper for [r/KickOpenTheDoor](https://www.reddit.com/r/KickOpenTheDoor/).

It pulls boss-raid data from the KOTD auto-bot's comments on Reddit, parses the attack logs into a local SQLite database, and exposes slash commands for raid analysis, damage calculations, and weapon recommendations.

## What it does

- **Reddit scraping** — Uses `asyncpraw` to read recent boss posts and the KickOpenTheDoorBot's attack comments, then parses each attack (user, weapon, damage, weakness/resist) into a local SQLite database (`cogs/kotd.db`). A background task keeps attack data up to date.
- **Raid analysis** — Summarizes raid times for a boss (who killed it, when, over a configurable number of recent kills).
- **Damage math** — Estimates attack damage from player skill levels, weapon stats, boss weakness/resist types, and bloodlust.
- **Weapon suggestions** — Recommends the best melee/range/mage weapon for a player given their stats and boss matchup, using the weapon data in `cogs/kotd_items.txt` and `cogs/kotd_weap_stats.txt`.
- **Database export** — Runs a SQL query and returns the results as a `.csv` file.

### Commands

| Command | Description |
| --- | --- |
| `/ping` | Responds with bot latency. |
| `/echo` | Echoes a message back. |
| `/ship` | Fun compatibility rating between two things. |
| `/kotd update_db` | Scrape recent (or specific) bosses into the local database. *(bot owner only)* |
| `/kotd raidtimes` | Raid summary for a boss, with boss-name autocomplete. |
| `/kotd update_weapons` | Refresh the weapon database from the item files. |
| `/kotd calc` | Estimated damage based on your parameters. |
| `/kotd best_weap` | Weapon suggestions based on player stats. |
| `/kotd export_db` | Run a SQLite query and get a `.csv` of the results. |
| `!reload` | Reload all cogs and re-sync slash commands for the guild. *(bot owner only)* |

## Installation

### Prerequisites

- Python 3.10+ (uses modern type hint syntax)
- A Discord application/bot with the **Message Content** and **Server Members** intents enabled
- A Reddit app (script type) with credentials for `asyncpraw`
- `ffmpeg`/`libnacl` are not required; no audio features are used

### Setup

1. **Clone the repository**

   ```sh
   git clone git@github.com:KattonTCM/kotd-discord-bot.git
   cd kotd-discord-bot
   ```

2. **Install dependencies**

   ```sh
   python -m venv .venv
   source .venv/bin/activate
   pip install discord.py asyncpraw pandas numpy
   ```

3. **Configure secrets**

   Create a `secret.py` in the project root (it is gitignored) with:

   ```python
   DISCORD_TOKEN = "your-discord-bot-token"
   BOT_ID = 123456789012345678
   ```

   Create a `praw.ini` in the project root for Reddit OAuth credentials (used by `asyncpraw`):

   ```ini
   [CottonTCM]
   client_id=...
   client_secret=...
   user_agent=A r/kickopenthedoor Data Scraper Bot by u/CottonTCM
   ```

4. **Create the logs directory**

   ```sh
   mkdir -p logs
   ```

5. **Run the bot**

   ```sh
   python bot.py
   ```

   On Linux you can use the helper script, which pulls the latest code before starting:

   ```sh
   ./start.sh
   ```

## Project layout

```
├── bot.py                 # Bot entrypoint, cog loading, owner-only !reload command
├── settings.py            # Logging config + secrets (discord token, bot id, owner ids)
├── start.sh               # git pull + run (Linux convenience script)
├── secret.py              # (not tracked) discord token / bot id
└── cogs/
    ├── kotd.py            # KOTD cog: scraping, database, raid/damage commands
    ├── kotd_items.txt     # Weapon/item list data
    ├── kotd_weap_stats.txt# Weapon stats data
    └── misc.py            # ping / echo / ship commands
```