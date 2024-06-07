import praw
import os
from dotenv import load_dotenv
load_dotenv()

import boss
import raidtimes

def main():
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
        return 1

    # Run any additional scripts


    for bossid in boss.get_Bosses(reddit, 50, False):
        guy = boss.Boss(reddit, bossid)
        guy.export_rawBotComments()
        guy.export_cleanedAttacks()

        times = raidtimes.get_replies_in_range(reddit,bossid,30)
        raidtimes.export_raid_times(times)



    # Exits program.

if __name__ == "__main__":
    main()