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
    @database.command(name="update_raw", description="Push raw kotd bot comments into local db.")
    @apc.describe(num_bosses="number of recent bosses to retrieve",boss_id="id of boss")

    async def update_raw(self, interaction: discord.Interaction, num_bosses: int, boss_id:str=None, silent:bool=False):
        # Update only 1 boss
        if(boss_id != None and num_bosses == 1):
            await interaction.response.send_message(f"Grabbing Boss. . .\nThis may take a minute. . .")
            comments = await get_raw_botComments(self.reddit, boss_id)
            msg = export_rawBotComments(comments)
            if not silent:
                    if msg:
                        await interaction.channel.send(f"Error in exporting {boss_id} to database.")
                    else:
                        await interaction.channel.send(f"Successfully exported {boss_id} to database.")
                        logging.info(f"Committed {boss_id} to database.")

        # Update Most Recent num_bosses
        else:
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
        
        await interaction.channel.send(f"Done updating raw comments.")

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

""" === Raw Comments ==="""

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

""" === Attacks === """

# REQUIRES: raw_bot_comments containing bossid stored in database
# EFFECT: Returns list of attacks on specified bossid
def get_attacks_from_raw(bossid:str):
    attacks_list = []
    logging.info(f"Fetching all attacks on {bossid} found in database. . .")
    db = sqlite3.connect("kotd.db")
    cursor = db.cursor()
    try:
        cursor.execute(f"""SELECT * FROM raw_bot_comments WHERE (boss_id = "{bossid}" AND body LIKE "%Damage Breakdown%")""")
        attacks_list = cursor.fetchall()
        print(f"Successfully fetched all attacks on {bossid} from database.")
    except:
        print(f"ERROR: get_attacks failed.")
    db.close()
    return attacks_list

# REQUIRES: valid attack for attack body
# EFFECT: Cleans up raw attack body
def clean_attack_body(body:str):
    body = body.lower()

    body = body.replace("boss hp remaining!","BossHP")
    body = body.replace("hp remaining"," HPLeft")
    body = body[body.find("damage breakdown"):body.find(" HPLeft")]

    body = body.replace(" (*shattered*)","")
    body = body.replace(" xp","_xp")

    # Replaces all variants of Magic
    body = body.replace("magic_xp","mage_xp").replace("✨","🔮").replace("🪄","🔮")

    # Replaces all variants of Ranged
    body = body.replace("ranged","range")

    # Formats into a list to work through
    body = body.replace("\n","").replace(":-","").replace("**","").replace("+","").replace("damage","|").split("|")
    attacks = []
    [attacks.append(line) for line in body if ((line != '') & (line != '\u200e'))]

    return attacks[2:]

# EFFECT: Returns a string if there is a weapon in the list
def return_weaponline(attack:list):
    emojis = ['🎆','⚔️','🔮','🏹']
    for item in attack:
        if 'xp' in item:
            continue
        
        for emoji in emojis:
            if emoji in item:
                return item
    return None

# EFFECT: Returns (weapon, damage) if a weapon is found in the attack list.
def return_weapon(attack:list):
    weapon_line = return_weaponline(attack)
    if weapon_line != None:
        weapon_line = weapon_line.split(" ")
        damage = weapon_line[1]
        weapon = " ".join(weapon_line[2:])
        return weapon, damage
    # Else
    return None, None

# EFFECT: Returns a string from a list if a substring is found
def extract_subData(data:list, subdata:list):
    for item in data:
        for substring in subdata:
            if substring in item:
                return item
                break
    return None

# EFFECT: Returns an index (split by " ") if a substring is found in a string in a list
def extract_by_index(data:list, subdata:list, index:list):
    extract = extract_subData(data, subdata)
    try:      
        extract = extract.split(" ")
        return extract[index[0]]
    except:
        return None

# REQUIRES: valid comment tuple (pull from database if needbe)
# EFFECT: Returns a neat dictionary of attack data.
def get_attack(raw_comment:tuple):
    # Unpacks the Tuple & Grabs Parent Information
    bossid, commentid, parentid, body, user, flair, time = raw_comment

    # Processing the attack data
    attack = clean_attack_body(body)

    # Data format
    data = {
        "user": user,
        "flair": flair,
        "total_dmg": extract_by_index(attack,["total"],[0]),
        "baseroll": extract_by_index(attack,['🎲'],[1]),
        "attack_type": extract_by_index(attack,['📚'],[2]),
        "type_dmg": extract_by_index(attack,['📚'],[1]),
        "dmg_taken": extract_by_index(attack,['💥'],[1]),
        "gold": extract_by_index(attack,["gold"],[1]),
        "type_exp": None,
        "con_exp": extract_by_index(attack,["constitution_xp"],[1]),
        "rp": extract_by_index(attack,['🏅'],[1]),
        "weap_name": None,
        "weap_dmg": None,
        "element_dmg": None,
        "strength_dmg": None,
        "event": extract_by_index(attack,['💫','🔨','🦘','🍽️','🍔'],[1]),
        "strike_bonus": extract_by_index(attack,['⏱'],[1]),
        "crit_multiplier": extract_by_index(attack,['🎯'],[1]),
        "new_player_bonus": extract_by_index(attack,['🌱️'],[1]),
        "kill_bool": None,
        "bloodlust_bool": None,
        "parry": extract_by_index(attack,['⚠️'],[1]),
        "weaken": extract_by_index(attack,['🦾'],[1]),
        "boss_hp_left": extract_by_index(attack,["BossHP"],[0]),
        "unix": time,
        "boss_id": bossid,
        "comment_id": commentid,
    }

    # Extracting special data from the attack and adding it to the data dictionary.
    data["type_exp"] = extract_by_index(attack,[f"{data['attack_type']}_xp"],[1])
    if extract_subData(attack,['🪓️','☠️']) != None:
        data["kill_bool"] = 1
    if extract_subData(attack,['😡']) != None:
        data["bloodlust_bool"] = 1

    # Adding data is a weapon exists
    weap, dmg = return_weapon(attack)
    if weap != None:
        data["weap_name"] = weap
        data["weap_dmg"] = dmg
        elements = ["curse","bless","fire","water","synthetic","organic","moon","sun","air","earth"]
        element_line = extract_subData(attack, elements)
        if element_line != None and 'neutral' not in element_line:
            data["element_dmg"] = element_line.split(" ")[1]
        # Removes element line so that we can find strength
        for item in attack:
            if '🌟' in item or '🛡️' in item or '⚖️' in item:
                attack.remove(item)
                break
        try:
            data["strength_dmg"] = extract_by_index(attack,["resistance","strength"],[1])
        except:
            data["strength_dmg"] = 0
    
    return data

