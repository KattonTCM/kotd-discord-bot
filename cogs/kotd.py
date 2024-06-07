import discord
from discord import app_commands as apc
from discord.ext import commands

import os
from dotenv import load_dotenv
load_dotenv(".env")

import sqlite3
import asyncpraw
import asyncio
import re
import logging

class MyGroup(apc.Group):
        ...

class KOTD(commands.Cog):
    def __init__(self, bot: commands.Bot, reddit:asyncpraw.Reddit):
        self.bot = bot
        self.reddit = reddit

    def __del__(self):
         self.db.close()

    database = MyGroup(name='database',description='A set of commands to deal with the database.')
    @database.command(name="update_raw", description="Push some raw kotd bot comments into the local database.")
    @apc.describe(num_bosses="number of recent bosses to retrieve")

    async def update_raw(self, interaction: discord.Interaction, num_bosses: int, silent:bool=False):
        await interaction.response.send_message(f"Grabbing Bosses. . .\nThis may take a minute. . .")
        bosses = await get_bosses(self.reddit, num_bosses, False)
        for boss in bosses:
            comments = await get_raw_botComments(self.reddit, boss)
            msg = export_rawBotComments(comments)
            if not silent:
                if msg:
                    await interaction.channel.send(f"Error in exporting {boss} to database.")
                else:
                    await interaction.channel.send(f"Successfully exported {boss} to database.")
                    logging.info(f"Committed {boss} to database.")

async def setup(bot):
    # Reddit Variales
    reddit = asyncpraw.Reddit(
        "CottonTCM",
        user_agent = "A r/kickopenthedoor Data Scraper Bot by u/CottonTCM",
    )
    logging.info(f"Logging into reddit.")
    # Checks if login was successful
    try:
        user = await reddit.user.me()
        logging.info(f"Successfully logged in as u/{user}")
    except:
        logging.info(f"Error in accessing reddit. Check credentials.\nExiting Program . . . ")

    await bot.add_cog(KOTD(bot,reddit))


"""------------------------------------------------

KOTD SCRIPTS

------------------------------------------------"""

# EFFECT: Returns a list of bossids from r/kickopenthedoor
async def get_bosses(reddit:asyncpraw.Reddit, limit:int, alive_bool=True):
    logging.info(f"Searching last {limit} bosses. . .")
    bosses = []
    kotd = await reddit.subreddit('kickopenthedoor')
    if alive_bool:
        async for boss in kotd.new(limit=limit):
            flair = boss.link_flair_text
            if re.search("[0-9+]/[0-9]+",flair):
                bosses.append(boss.id)
        logging.info(f"Found {len(bosses)} Bosses. Returning. . .")
    else:
        async for boss in kotd.new(limit=limit):
            bosses.append(boss.id)

    return bosses

# EFFECT: Returns a tuple (user, flair, unix_time)
async def get_User(reddit:asyncpraw.Reddit, commentid:str):
    comment = await reddit.comment(id=commentid)

    # Grabs the comment's author
    user = comment.author
    if user != None:
        user = str(user).replace("Redditor(name='","").replace("')","")
    else:
        user = "[deleted]"
    
    # Grabs a user's team based on reddit flair
    flair = comment.author_flair_text
    try:
        for team in ['Troll','Demon','Dragon','Kobold','Gnome','Undead','Plant','Slime']:
            if (team in flair):
                flair = team
                break
    except:
        flair = "[deleted]"

    time = comment.created_utc

    return user, flair, time

# EFFECT: Returns a list of all raw comments formatted
#         (bossid, comment_id, parent_id, body, user, flair, time)
async def get_raw_botComments(reddit:asyncpraw.Reddit, bossid:str):
    logging.info(f"Retrieving raw comments from {bossid}. . .")
    botcomments = []
    # Grabbing submission comments
    submission = await reddit.submission(id=bossid)
    comments = await submission.comments()
    await comments.replace_more(limit=None)
    all_comments = await comments.list()
    
    for comment in all_comments:
       # Only process comments made by the bot
        if comment.is_submitter:
            user, flair, time = await get_User(reddit, comment.parent_id)
            body = comment.body
            body = body.replace('"','')
            comment_info = (bossid, comment.id, comment.parent_id, body, user, flair, time)
            botcomments.append(comment_info)

    logging.info(f"Finished retrieving raw bot comments from {bossid}.")
    return botcomments

# MODIFIES: database file (kotd.db)
# EFFECT: Exports the formatted botcomments into the database.
def export_rawBotComments(botcomments:list):
    db = sqlite3.connect("kotd.db")
    cursor = db.cursor()

    logging.info(f"Exporting raw bot comments to database. . .")
    try:
        cursor.execute("""CREATE TABLE IF NOT EXISTS raw_bot_comments(
                        boss_id       TEXT,
                        comment_id    TEXT UNIQUE, 
                        parent_id     TEXT, 
                        body          TEXT,
                        user          INT,
                        flair         TEXT,
                        unix          INT
                        )""")
        for reply in botcomments:
            cursor.execute(f"""INSERT OR IGNORE INTO raw_bot_comments VALUES("{reply[0]}","{reply[1]}","{reply[2]}","{reply[3]}","{reply[4]}","{reply[5]}","{reply[6]}")""")
        db.commit()
        logging.info(f"Finished exporting raw bot comments to database.")
        db.close()
        return 0
    except Exception as e:
        logging.info(f"ERROR: failed to export raw comments\n{type(e).__name__}: {e}")
        db.close()
        return 1















