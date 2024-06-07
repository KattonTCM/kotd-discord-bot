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

import settings

def is_bot_owner(interaction:discord.Interation):
    userid = int(interaction.user.id)
    if userid == settings.KAT_ID or userid == settings.EEL_ID:
        return True
    return False


class MyGroup(apc.Group):
        ...

class KOTD(commands.Cog):
    def __init__(self, bot: commands.Bot, reddit:asyncpraw.Reddit):
        self.bot = bot
        self.reddit = reddit
        script_dir = os.path.abspath(os.path.dirname(__file__))
        self.database = os.path.join(script_dir, "kotd.db")
        self.teams_color = {'Troll':3619903,
                  'Demon':12592402,
                  'Dragon':15277667,
                  'Kobold':13943198,
                  'Gnome':33410,
                  'Undead':12294596,
                  'Plant':6881024,
                  'Slime':14021335}

    kotd = MyGroup(name='kotd',description='A set of commands regarding kotd.')

    # EFFECT: Updates the database (raw_bot_comments, attack_data)
    @kotd.command(name="update_database", description="Push kotd bot comments into local db.")
    @apc.check(is_bot_owner())
    @apc.describe(num_bosses="number of recent bosses to retrieve",boss_id="id of boss")
    async def update_boss(self, interaction: discord.Interaction, num_bosses: int, boss_id:str=None, silent:bool=False):
        boss_id = convert_link_to_id(boss_id)
        num_so_far = 0
        # Update only 1 boss
        if(boss_id != None and num_bosses == 1):
            await interaction.response.send_message(f"Grabbing Boss. . .\nThis may take a minute. . .")
            comments = await get_raw_botComments(self.reddit, boss_id)
            msg = export_rawBotComments(self.database, comments)
            export_attacks(self.database, boss_id)

            if not silent:
                    if msg:
                        await interaction.channel.send(f"Error in exporting {boss_id} to database.")
                    else:
                        num_so_far += 1
                        await interaction.channel.send(f"[ {num_so_far}/{num_bosses} ] Successfully exported {boss_id} to database.")
                        logging.info(f"[ {num_so_far}/{num_bosses} ] Committed {boss_id} to database.")

        # Update Most Recent num_bosses
        else:
            await interaction.response.send_message(f"Grabbing Bosses. . .\nThis may take a minute. . .")
            bosses = await get_bosses(self.reddit, num_bosses, False)
            for boss in bosses:
                if(boss_in_db(self.database,boss,"attack_data")):
                    num_so_far += 1
                    await interaction.channel.send(f"Already exists in database. Skipping {boss}. . .")
                    continue # Add boss manually if you're missing data. This is to prevent going over repeats in mass updates.
                comments = await get_raw_botComments(self.reddit, boss)
                msg = export_rawBotComments(self.database, comments)
                export_attacks(self.database, boss)
                if not silent:
                    if msg:
                        await interaction.channel.send(f"Error in exporting {boss} to database.")
                    else:
                        num_so_far += 1
                        await interaction.channel.send(f"[ {num_so_far}/{num_bosses} ] Successfully exported {boss} to database.")
                        logging.info(f"[ {num_so_far}/{num_bosses} ] Committed {boss} to database.")
        
        await interaction.channel.send(f"Done updating.")

    # EFFECT: Returns raidtimes embed.
    @kotd.command(name="raidtimes", description="Discord, not stackblitz, edition.")
    @apc.describe(boss_id="ID of boss to lookup.",range="seconds away from the kill time")
    async def raidtimes(self, interaction:discord.Interaction, boss_id:str, range:int=15):
        await interaction.response.send_message("Fetching raidtimes. . .\nGive me a moment. . .")
        boss_id = convert_link_to_id(boss_id)
        # Returns if the boss is alive.
        alive = await check_alive(self.reddit, boss_id)
        if(alive != 0):
            return

        #Checks if the boss exists in the database yet.
        in_db = boss_in_db(self.database, boss_id,"raw_bot_comments")
        if not in_db:
            try:
                comments = await get_raw_botComments(self.reddit, boss_id,200)
                export_rawBotComments(self.database, comments)

            except Exception as e:
                logging.error(f"ERROR: failed to add boss data to db\n{type(e).__name__}: {e}")
        
        # Creates raidtimes
        times = format_raid_times(get_replies_in_range(self.database,boss_id,range))
        export_raid_times(self.database, times)

        # Fetches from database (sorted)
        db = sqlite3.connect(self.database)
        cursor = db.cursor()
        cursor.execute(f"""SELECT * FROM raid_times WHERE boss_id = "{boss_id}" """)
        times = cursor.fetchall()
        db.close()

        # attempt to send raidtimes
        try:
            raid_times = discord.Embed(title=f"Raidtimes for {boss_id}")
            raid_times.set_author(name=f"Raidtimes for {boss_id}",
                                  url="https://reddit.com/r/KickOpenTheDoor/comments/{boss_id}")
            
            kill_user = ""
            kill_team = ""
            # Adds timestamps for each person on raidtimes
            for row in times:
                comment_link = f"https://reddit.com/r/kickopenthedoor/comments/{row[0]}/comment/{row[1][3:]}"
                
                hp = "" if row[8] is None else row[8]

                field_value = f"""[{row[3]} ({row[4]})]({comment_link}): {row[2]}s {row[6]} {row[8]}\n{row[5]} {row[7]}"""
                field_value = field_value.replace("None","")
                
                if "-" in str(hp) or hp == 0:
                    kill_user = f"{row[3]} ({row[4]})"
                    kill_team = row[4]

                raid_times.add_field(name='',
                                     value=field_value,
                                     inline=False)
            
            raid_times.title = kill_user
            kill_team = self.teams_color[kill_team] if kill_team in self.teams_color.keys() else self.teams_color["Troll"]
            raid_times.color = kill_team
            
            await interaction.channel.send(embed=raid_times)

        except Exception as e:
            logging.error(f"ERROR: failed to push raidtimes to discord\n{type(e).__name__}: {e}")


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

# EFFECT: Returns a submission id from reddit link
def convert_link_to_id(reddit_link:str):
    if reddit_link == None:
        return reddit_link

    if "reddit" in reddit_link:
        reddit_link = reddit_link.split("/")
        return reddit_link[6]
    else:
        return reddit_link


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

# EFFECT: Returns true if boss exists in raw_bot_comment table of database.
def boss_in_db(database, bossid:str, table:str):
    db = sqlite3.connect(database)
    cursor = db.cursor()
    try:
        cursor.execute(f""" SELECT COUNT(*) FROM {table} WHERE boss_id = '{bossid}' """)
        in_db = bool(cursor.fetchone()[0])
    except:
        return False
    db.close()
    return in_db

# EFFECT: Returns list of unique boss_id in raw_bot_comment table of database
def unique_bosses(database):
    db = sqlite3.connect(database)
    cursor = db.cursor()

    cursor.execute(F"""SELECT DISTINCT boss_id FROM raw_bot_comments""")
    bosses = cursor.fetchall()
    db.close()
    return bosses

""" === Raw Comments ==="""

# EFFECT: Returns a list of all raw comments formatted
#         (bossid, comment_id, parent_id, body, user, flair, time)
async def get_raw_botComments(reddit:asyncpraw.Reddit, bossid:str, limit=None):
    logging.info(f"Retrieving raw comments from {bossid}. . .")
    botcomments = []
    # Grabbing submission comments
    submission = await reddit.submission(id=bossid, fetch=False)
    submission.comment_sort = "new"
    await submission.load()
    comments = await submission.comments()
    await comments.replace_more(limit=limit)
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

# MODIFIES: database file
# EFFECT: Exports the formatted botcomments into the database.
def export_rawBotComments(database, botcomments:list):
    db = sqlite3.connect(database)
    cursor = db.cursor()

    logging.info(f"Exporting raw bot comments to {database}. . .")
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
        logging.info(f"Finished exporting raw bot comments to {database}.")
        db.close()
        return 0
    except Exception as e:
        logging.error(f"ERROR: failed to export raw comments\n{type(e).__name__}: {e}")
        db.close()
        return 1

""" === Attacks === """

# REQUIRES: raw_bot_comments containing bossid stored in database
# EFFECT: Returns list of attacks on specified bossid
def get_attacks_from_raw(database, bossid:str):
    attacks_list = []
    logging.info(f"Fetching all attacks on {bossid} found in database. . .")
    db = sqlite3.connect(database)
    cursor = db.cursor()
    try:
        cursor.execute(f"""SELECT * FROM raw_bot_comments WHERE (boss_id = "{bossid}" AND body LIKE "%Damage Breakdown%")""")
        attacks_list = cursor.fetchall()
        logging.info(f"Successfully fetched all attacks on {bossid} from database.")
    except:
        logging.info(f"ERROR: get_attacks failed.")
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
    body = body.replace("magic","mage").replace("✨","🔮").replace("🪄","🔮")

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

# MODIFIES: database file
# EFFECT: Exports formatted attack comments into the database
def export_attacks(database, bossid:str):
    logging.info(f"Exporting cleaned attacks to {database}")
    db = sqlite3.connect(database)
    cursor = db.cursor()

    try:
        cursor.execute("""CREATE TABLE IF NOT EXISTS attack_data(
                                user                TEXT,
                                flair               TEXT,
                                total_dmg           REAL,
                                baseroll            REAL,
                                attack_type         TEXT,
                                type_dmg            REAL,
                                dmg_taken           REAL,
                                gold                REAL,
                                type_exp            REAL,
                                con_exp             REAL,
                                rp                  REAL,
                                weap_name           TEXT,
                                weap_dmg            REAL,
                                element_dmg         REAL,
                                strength_dmg        REAL,
                                event               REAL,
                                strike_bonus        REAL,
                                crit_multiplier     REAL,
                                new_player_bonus    REAL,
                                kill_bool           INT,
                                bloodlust_bool      INT,
                                parry               REAL,
                                weaken              REAL,
                                boss_hp_left        REAL,
                                unix                INT,
                                boss_id             TEXT,
                                comment_id          TEXT UNIQUE
                                )""")

        for comment in get_attacks_from_raw(database, bossid):
            attack = get_attack(comment)
            keys = ", ".join(attack.keys())
            placeholders = ':'+', :'.join(attack.keys())
            query = f"""INSERT OR IGNORE INTO attack_data ({keys}) VALUES ({placeholders})"""
            cursor.execute(query,attack)
            db.commit()
        logging.info(f"Finished exporting cleaned attacks of {bossid}.")
    except Exception as e:
        logging.error(f"ERROR: Failed to export cleaned attacks of {bossid}.\n{type(e).__name__}: {e}")
    
    db.close()

""" === Raidtimes === """

# EFFECT: Returns whether a boss is currently alive or dead
async def check_alive(reddit:asyncpraw.Reddit, bossid):
    boss = await reddit.submission(id=bossid)
    flair = boss.link_flair_text
    if re.search("[0-9+]/[0-9]+", flair):
        return 1
    
    elif "Boss executed" in flair or "Boss slain" in flair:
        return 0
    
    return 1

# REQUIRES: boss is dead and its raw comments are stored in the db
# EFFECT: returns the kill time (in unix :))
def find_kill_time(database, bossid:str):
    db = sqlite3.connect(database)
    cursor = db.cursor()
    try:
        cursor.execute(f"""SELECT unix FROM attack_data WHERE (boss_id = "{bossid}" AND kill_bool = "1")""")
        data = cursor.fetchone()[0]
        db.close()
        return data
    except Exception as e:
        db.close()
        logging.error(f"ERROR: failed to find kill time\n{type(e).__name__}: {e}")
        return None

# EFFECT: Gets all the bot replies within range of kill time
def get_replies_in_range(database, bossid:str, range:int):
    db = sqlite3.connect(database)
    cursor = db.cursor()
    try:
        kill_time = find_kill_time(database,bossid)
        if(kill_time != None):
            start = kill_time - range
            end = kill_time + range
            cursor.execute(f"""SELECT * FROM raw_bot_comments 
                            WHERE (boss_id = "{bossid}" AND unix >= "{start}" AND unix <= "{end}")
                            ORDER BY comment_id ASC""")
            data = cursor.fetchall()
            db.close()
            return data
    except Exception as e:
        logging.error(f"ERROR: failed to get get replies within range\n{type(e).__name__}: {e}")
        db.close()

# EFFECT: Formats replies within range into something parsable by sqlite
def format_raid_times(fetched_times:list):
    min_time = fetched_times[0][6]
    formatted_times = []
    for row in fetched_times:
        time = (row[6]) - (min_time)
        user = row[4]
        flair = row[5]
        bossid = row[0]
        commentid = row[2]
        
        body = clean_attack_body(row[3])
        weap_name, weap_dmg = return_weapon(body)
        attk_type = extract_by_index(body,["xp"],[0])
        total_dmg = extract_by_index(body,["total"],[0])
        hp_left = extract_by_index(body,["BossHP"],[0])

        formatted_times.append((bossid,commentid,time,user,flair,attk_type,total_dmg,weap_name,hp_left))
            
    return formatted_times

# MODIFIES: database file
# EFFECT: Exports formatted raidtimes to db
def export_raid_times(database, formatted_times:list):
    logging.info(f"Exporting raidtimes to {database}. . .")
    db = sqlite3.connect(database)
    cursor = db.cursor()

    cursor.execute("""CREATE TABLE IF NOT EXISTS raid_times(
                        boss_id         TEXT,
                        comment_id      TEXT UNIQUE, 
                        time            TEXT, 
                        user            TEXT,
                        flair           TEXT,
                        attk_type       TEXT,
                        total_dmg       REAL,
                        weap_name       TEXT,
                        boss_hp_left    REAL
                        )""")

    try:
        cursor.execute(f""" DELETE FROM raid_times WHERE boss_id ='{formatted_times[0][0]}' """)
        for comment in formatted_times:
            cursor.execute(f"""INSERT OR IGNORE INTO raid_times VALUES("{comment[0]}","{comment[1]}","{comment[2]}","{comment[3]}","{comment[4]}","{comment[5]}","{comment[6]}","{comment[7]}","{comment[8]}")""")
        db.commit()
        
        logging.info(f"Finished exporting raidtimes to {database}")

    except Exception as e:
        logging.error(f"ERROR: failed to export raidtimes to database\n{type(e).__name__}: {e}")
    
    db.close()