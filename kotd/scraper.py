import praw
import os

from dotenv import load_dotenv
load_dotenv("reddit.env")

import boss
import raidtimes

# Logs into Reddit using credentials from reddit.env
reddit = praw.Reddit(
    client_id = os.getenv("REDDIT_CLIENT_ID"),
    client_secret = os.getenv("REDDIT_CLIENT_SECRET"),
    password = os.getenv("REDDIT_PASSWORD"),
    username = os.getenv("REDDIT_USERNAME"),
    user_agent = "A r/kickopenthedoor Data Scraper Bot by u/CottonTCM",
)
print(f"Logging into reddit.")
# Checks if login was successful
try:
    print(f"Successfully logged in as u/{reddit.user.me()}")
except:
    print(f"Error in accessing reddit. Check credentials.\nExiting Program . . . ")

def get_raidtimes(boss_id):
    for bossid in [boss_id]:
        b = boss.Boss(reddit, bossid)
        b.export_cleanedAttacks()

        times = raidtimes.get_replies_in_range(reddit,bossid,30)
        raidtimes.export_raid_times(raidtimes.format_raid_times(times))

    return raidtimes.return_raid_times(boss_id)

def main():
    # Run any additional scripts
    print(get_raidtimes("1d9sc3b"))

    # Exits program.

if __name__ == "__main__":
    main()