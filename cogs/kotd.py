import discord
from discord import app_commands as apc
from discord.ext import tasks, commands

import os

import typing

import sqlite3
import asyncpraw
import re
import logging
import pandas as pd
import numpy as np
import settings

class MyGroup(apc.Group):
        ...

# Returns true is user is kat or eel
def is_bot_owner(interaction:discord.Interaction):
        userid = int(interaction.user.id)
        if userid == settings.KAT_ID or userid == settings.EEL_ID:
            return True
        return False

# Gets file path of string object in cog
def get_local_object(file:str):
    script_dir = os.path.abspath(os.path.dirname(__file__))
    return os.path.join(script_dir,file)

class KOTD(commands.Cog):
    def __init__(self, bot: commands.Bot, reddit:asyncpraw.Reddit):
        self.bot = bot
        self.reddit = reddit
        self.database = get_local_object("kotd.db")
        self.teams_color = {'Troll':3619903,
                  'Demon':12592402,
                  'Dragon':15277667,
                  'Kobold':13943198,
                  'Gnome':33410,
                  'Undead':12294596,
                  'Plant':6881024,
                  'Slime':14021335}
        update_weapon_db_file(self.database)
        self.update_attacks.start()
    
    def cog_unload(self):
        self.update_attacks.cancel()
        
    kotd = MyGroup(name='kotd',description='A set of commands regarding kotd.')

    # EFFECT: Updates the database (raw_bot_comments, attack_data)
    @kotd.command(name="update_database", description="Push kotd bot comments into local db.")
    @apc.check(is_bot_owner)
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
                alive = await check_alive(self.reddit, boss)
                if alive:
                    num_so_far += 1
                    if not silent:
                        await interaction.channel.send(f"[ {num_so_far}/{num_bosses} ] Boss is alive. Skipping {boss}. . .")
                    continue
                if(boss_in_db(self.database,boss,"attack_data")):
                    num_so_far += 1
                    if not silent:
                        await interaction.channel.send(f"[ {num_so_far}/{num_bosses} ] Already exists in database. Skipping {boss}. . .")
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
            await interaction.channel.send("ERROR: Can't find raidtimes of an alive boss. / Not a boss.")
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
                                  url=f"https://reddit.com/r/KickOpenTheDoor/comments/{boss_id}")
            
            kill_user = ""
            kill_team = ""
            # Adds timestamps for each person on raidtimes
            for row in times:
                comment_link = f"https://reddit.com/r/kickopenthedoor/comments/{row[0]}/comment/{row[1][3:]}"
                
                hp = "" if row[8] is None else row[8]

                field_value = f"""[{row[3]} ({row[4]})]({comment_link}): {row[2]}s {row[6]} {row[8]}\n{row[5]} {row[7].title()}"""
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

    @raidtimes.autocomplete("boss_id")
    async def raidtimes_autocomplete(self,interaction:discord.Interaction,current:str) -> typing.List[apc.Choice[str]]:
        last_five_bosses = get_recent_bosses(self.database)
        bosses = []
        count = 0
        for boss in last_five_bosses:
            if count >= 5:
                return bosses

            title = get_boss_title(self.database, boss)
            if current in title:
                bosses.append(apc.Choice(name=title,value=boss))
                count += 1
        return bosses

    #EFFECT: Updates weapons database
    @kotd.command(name="update_weapons",description="Updates weapon database")
    @apc.check(is_bot_owner)
    async def update_weapons(self, interaction:discord.Interaction):
        update_weapon_db_attacks(self.database)
        await interaction.response.send_message("Updated the weapons database!")

    # EFFECT: Calculates average damage
    @kotd.command(name="calc",description="Calculates damage done by a weapon")
    @apc.describe(level="Your level as an int", weap_id="Weapon id", effectiveness="Elemental effectiveness against boss",boss_type="Type of boss",bloodlust="Blusty?")
    async def calc(self, interaction:discord.Interaction, 
                   level:int,
                   weap_id:int,
                   effectiveness:typing.Literal["🌟 weak 🌟","⚖️ noot ⚖️","🛡️ resist 🛡️"]="🌟 weak 🌟", 
                   boss_type:typing.Literal["⚔️","🏹","🔮","none"]="none", 
                   bloodlust:bool=False):
        
        weak = "all" if "weak" in effectiveness else "none"
        resist = "all" if "resist" in effectiveness else "none"

        weapon = get_weapon_from_id(self.database, weap_id)
        dmg = get_dmg(level, weapon, weak, resist, boss_type, bloodlust)
        emote = get_dmg_react(dmg)
        await interaction.response.send_message(F"Your damage is about 🤏 {dmg} ({emote}).")
    
    # EFFECT: Returns a list of the best 5 weapons
    @kotd.command(name="best_weap",description="Need a weapon suggestion?")
    @apc.describe(melee_level="Melee levels",range_level="Range levels",mage_level="Mage levels",
                  weakness="String of weaknesses",resist="String of resists",
                  boss_type="Type of boss",
                  ignore_meleelevels="Melee prestiege?",
                  ignore_rangelevels="Range prestiege?",
                  ignore_magelevels="Mage prestiege?",
                  ignore_events="Ignore non-regular shop weapons.")
    async def best_weap(self, interaction:discord.Interaction,melee_level:int=1,range_level:int=1,mage_level:int=1,weakness:str="none",resist:str="none", 
                   boss_type:typing.Literal["⚔️","🏹","🔮","none"]="none",
                   ignore_meleelevels:bool=False,ignore_rangelevels:bool=False,ignore_magelevels:bool=False, ignore_events:bool=False):
        weaps = get_best_weapon(self.database,melee_level,range_level,mage_level,weakness,resist,boss_type,ignore_events,ignore_meleelevels,ignore_rangelevels,ignore_magelevels)
        summary = "**I reccommend that you use...**\n"
        for weapon in weaps:
            weapon = f"`ID: {weapon[0]}` | {weapon[3]}D {weapon[4]} {weapon[1]} {weapon[2]}\n"
            summary += weapon
        await interaction.response.send_message(summary)
    
    # EFFECT: Exports attack database to a .csv file
    @kotd.command(name="export_attacks", description="Exports attacks into a .csv file")
    @apc.describe(query="Query to of conditions for attack_data")
    @apc.check(is_bot_owner)
    async def export_attacks(self, interaction:discord.Interaction, query:str=""):
        await interaction.response.send_message("Exporting attacks. . .\nGive me a second. . .")
        export_attack_csv(self.database, query)
        logging.info("Exported attack_data into kotd_attacks.csv.")
        try:
            await interaction.channel.send("Success!", file=discord.File(get_local_object("kotd_attacks.csv")))
        except:
            await interaction.channel.send("Success! Could not send file however. . .")
    
    # EFFECT: Updates the database with the last 40 bosses every hour
    @tasks.loop(minutes=60)
    async def update_attacks(self):
        num_bosses = 40
        num_so_far = 0
        bosses = await get_bosses(self.reddit, num_bosses, False)
        for boss in bosses:
            alive = await check_alive(self.reddit, boss)
            if alive:
                num_so_far += 1
                logging.info(f"[ {num_so_far}/{num_bosses} ] Boss is alive. Skipping {boss}. . .")
                continue
            if(boss_in_db(self.database,boss,"attack_data")):
                num_so_far += 1
                logging.info(f"[ {num_so_far}/{num_bosses} ] Already exists in database. Skipping {boss}. . .")
                continue # Add boss manually if you're missing data. This is to prevent going over repeats in mass updates.
            comments = await get_raw_botComments(self.reddit, boss)
            msg = export_rawBotComments(self.database, comments)
            export_attacks(self.database, boss)
            if msg:
                logging.info(f"Error in exporting {boss} to database.")
            else:
                num_so_far += 1
                logging.info(f"[ {num_so_far}/{num_bosses} ] Committed {boss} to database.")
    
    @update_attacks.before_loop
    async def before_update_attacks(self):
        logging.info("Waiting. . .")
        await self.bot.wait_until_ready()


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

    cursor.execute(f"""SELECT DISTINCT boss_id FROM raw_bot_comments""")
    bosses = cursor.fetchall()
    db.close()
    return [ boss[0] for boss in bosses ]

# EFFECT: Returns X recent bosses in the database
def get_recent_bosses(database, num_bosses:int=0):
    db = sqlite3.connect(database)
    cursor = db.cursor()
    cursor.execute(f"""SELECT DISTINCT boss_id FROM attack_data ORDER BY unix DESC""")
    bosses = cursor.fetchall()
    db.close()
    if len(bosses) <= num_bosses:
        return
    bosses = [ boss[0] for boss in bosses ]
    if num_bosses == 0:
        return bosses
    return bosses[:num_bosses]

def get_boss_title(database, bossid:str):
    db = sqlite3.connect(database)
    cursor = db.cursor()
    cursor.execute(f"""SELECT DISTINCT boss_title from raw_bot_comments WHERE boss_id = "{bossid}" """)
    bosstitle = cursor.fetchone()
    db.close
    return bosstitle[0]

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
    title = submission.title
    title = title.replace('"','')
    comments = await submission.comments()
    await comments.replace_more(limit=limit)
    all_comments = await comments.list()
    
    for comment in all_comments:
       # Only process comments made by the bot
        if comment.is_submitter:
            user, flair, time = await get_User(reddit, comment.parent_id)
            body = comment.body
            body = body.replace('"','')
            comment_info = (bossid, comment.id, comment.parent_id, body, user, flair, time,title)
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
                        unix          INT,
                        boss_title    TEXT
                        )""")
        for reply in botcomments:
            cursor.execute(f"""INSERT OR IGNORE INTO raw_bot_comments VALUES("{reply[0]}","{reply[1]}","{reply[2]}","{reply[3]}","{reply[4]}","{reply[5]}","{reply[6]}","{reply[7]}")""")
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
    bossid, commentid, parentid, body, user, flair, time, boss_title = raw_comment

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

""" === Weapons === """

# EFFECT: Returns tuple of (id, name) from file
def get_weapon_id_name(filename:str):
    file = open(filename,"r",encoding='utf-8')
    weapons_list = []
    for item in file:
        item = item.lower()
        item = item.split(" ")
        weapon = " ".join(item[3:])
        weapon = weapon.replace('\n',"")
        weapons_list.append(tuple([item[1],weapon]))
    file.close()
    return weapons_list

# EFFECT: Returns tuple of (id, type, name, dmg, element, min_level) from file
def get_weapon_stats(filename:str):
    file = open(filename,"r",encoding='utf-8')
    weapons_list = []
    for item in file:
        item = item.lower()
        item = item.split()
        elmts = len(item)
        weap_id = int(item[0])
        weap_type = item[1]
        dmg = item[elmts - 5]
        dmg = float(dmg.replace("~",""))
        element = item[elmts - 4]
        level = int((item[elmts - 3]))
        name = " ".join(item[2:elmts - 5])
        name = name.replace("☆","")
        min_dmg = float(item[elmts - 2])
        max_dmg = float(item[elmts - 1])
                
        weapons_list.append(tuple([weap_id, weap_type,name,dmg,element,level,min_dmg,max_dmg]))
    file.close()
    return weapons_list

# EFFECT: Commits weapons list to db
def update_weapon_db_file(database,
                     stats_file=get_local_object("kotd_weap_stats.txt"),
                     info_file=get_local_object("kotd_items.txt")):
    db = sqlite3.connect(database)
    cursor = db.cursor()

    # Create table (if it doesn't exist)
    cursor.execute(f""" CREATE TABLE IF NOT EXISTS weapons(
                        id          INT UNIQUE,
                        type        TEXT,
                        name        TEXT, 
                        dmg         REAL,
                        element     TEXT,
                        min_level   INT,
                        min_dmg     REAL,
                        max_dmg     REAL
                        ) """)

    stats = get_weapon_stats(stats_file)
    for weapon in stats:
        query = f""" INSERT OR REPLACE INTO weapons VALUES("{weapon[0]}","{weapon[1]}","{weapon[2]}","{weapon[3]}","{weapon[4]}","{weapon[5]}","{weapon[6]}","{weapon[7]}") """
        cursor.execute(query)
        db.commit()

    db.close()

# EFFECT: Updates the weapons db based on attacks db
def update_weapon_db_attacks(database):
    db = sqlite3.connect(database)
    cursor = db.cursor()

    # Create table (if it doesn't exist)
    cursor.execute(f""" CREATE TABLE IF NOT EXISTS weapons(
                        id          INT UNIQUE,
                        type        TEXT,
                        name        TEXT, 
                        dmg         REAL,
                        element     TEXT,
                        min_level   INT,
                        min_dmg     REAL,
                        max_dmg     REAL
                        ) """)

    cursor.execute("SELECT name FROM weapons")
    weapon_names = cursor.fetchall()

    for weapon in weapon_names:
        weapon = weapon[0]
        cursor.execute(f"""SELECT user FROM attack_data WHERE weap_name = "{weapon}" """)
        name = cursor.fetchall()
        if len(name) == 0:
            continue
        
        cursor.execute(f"""SELECT MIN(weap_dmg) FROM attack_data WHERE weap_name = "{weapon}" """)
        min_dmg = cursor.fetchone()[0]
        cursor.execute(f"""SELECT MAX(weap_dmg) FROM attack_data WHERE weap_name = "{weapon}" """)
        max_dmg = cursor.fetchone()[0]

        cursor.execute(f"""SELECT min_dmg, max_dmg FROM weapons WHERE name = "{weapon}" """)
        current = cursor.fetchone()
        
        if current[0] is None:
            min_dmg = min_dmg if min_dmg < float(current[0]) else float(current[0])
        if current[1] is None:
            max_dmg = max_dmg if max_dmg > float(current[1]) else float(current[1])
        
        cursor.execute(f""" UPDATE weapons SET min_dmg = "{min_dmg}", max_dmg = "{max_dmg}" WHERE name = "{weapon}" """)
        db.commit()

    db.close()

# EFFECT: Returns list weapons from db
def get_weapon_list(database):
    db = sqlite3.connect(database)
    cursor = db.cursor()

    cursor.execute(F"""SELECT DISTINCT id, name FROM weapons WHERE dmg IS NOT NULL""")
    weapons = cursor.fetchall()
    db.close()
    weapon_list = []
    for weapon in weapons:
        weapon = (weapon[0],weapon[1])
        weapon_list.append(weapon)

    return (weapon_list)


""" === Damage === """

# EFFECT: Calculates average barehand damage
def barehand_dmg(level:int):
    lower = float(level * 0.1)
    upper = -4.37 + 3.88 * np.log(1.32*(level + 0.61) + 0.64)
    upper = lower if upper < lower else upper
    avg_dmg = 3.5 + (lower + upper) / 2
    return (avg_dmg)

# EFFECT: Returns the type that the boss is weak against.
def get_strongtype(boss_type:str):
    type_weak_noot_strong = [
    ("⚔️","🏹","🔮"),
    ("🔮","⚔️","🏹"),
    ("🏹","🔮","⚔️")
    ]
    for matches in type_weak_noot_strong:
        if boss_type == matches[1]:
            return matches[0]
    return "None"

# EFFECT: Returns the type that the boss resists.
def get_resisttype(boss_type:str):
    type_weak_noot_strong = [
    ("⚔️","🏹","🔮"),
    ("🔮","⚔️","🏹"),
    ("🏹","🔮","⚔️")
    ]
    for matches in type_weak_noot_strong:
        if boss_type == matches[1]:
            return matches[2]
    return "None"

# EFFECT: Get weapon from id
def get_weapon_from_id(database, weap_id:int):
    db = sqlite3.connect(database)
    cursor = db.cursor()

    cursor.execute(f"""SELECT * FROM weapons WHERE id = {weap_id}""")
    weapon = cursor.fetchone()
    db.close()
    return weapon

# EFFECT: Calculates average weapon damage from boss
def weapon_dmg(weapon, weakness:str="all", resist:str="none", boss_type:str="none"):
    is_weak = False
    if (weapon[4] in weakness) or ("all" in weakness):
        is_weak = True
    is_resist = False
    if (weapon[4] in resist) or ("all" in resist):
        is_resist = True
    
    is_type_strong = False
    emoji = get_strongtype(boss_type)
    if emoji in weapon[1]:
        is_type_strong = True
    is_type_resist = False 
    emoji = get_resisttype(boss_type)
    if emoji in weapon[1]:
        is_type_resist = True 

    multiplier = 1.0
    if is_weak:
        multiplier += (.1 + 1)/2
    
    if is_resist:
        multiplier += (-.3 - .6)/2

    if is_type_strong:
        multiplier += 0.1

    if is_type_resist:
        multiplier -= 0.1
    return (weapon[3] * multiplier)

# EFFECT: Calculates damage
def get_dmg(level:int, weapon, weakness="all", resist="none", boss_type:str="none", bloodlust=False):
    multiplier = 2 if bloodlust else 1
    damage = barehand_dmg(level) + weapon_dmg(weapon, weakness, resist, boss_type)
    return round(multiplier * damage,1)

# EFFECT: Returns appropiate emoji according to Gnome shenanigans
def get_dmg_react(dmg):
    emotes = ["0️⃣","1️⃣","2️⃣","3️⃣","4️⃣","5️⃣","6️⃣","7️⃣","8️⃣","9️⃣","🔟"]
    if dmg < 0:
        return "👀"
    if dmg <= 50.0:
        dmg = int(dmg / 5)
        return emotes[dmg]
    elif dmg < 100.0:
        dmg = int(dmg / 5)
        dmg_one = dmg - 10
        dmg_two = dmg - dmg_one
        dmg_one = emotes[dmg_one]
        dmg_two = emotes[dmg_two]
        return " ".join([dmg_two,dmg_one])

# EFFECT: Returns a list of some of the best weapons specifically for you.
def get_best_weapon(database,melee_level:int=1,range_level:int=1,mage_level:int=1,
                    weakness="none",resist="none",boss_type:str="none",ignore_events:bool=False,ignore_meleelevels:bool=False,ignore_rangelevels:bool=False,ignore_magelevels:bool=False):
    db = sqlite3.connect(database)
    cursor = db.cursor()
    cursor.execute(f""" CREATE TABLE IF NOT EXISTS best_weap(
                        id          INT UNIQUE,
                        type        TEXT,
                        name        TEXT, 
                        dmg         REAL,
                        element     TEXT
                    )""")
    
    cursor.execute(f"SELECT * FROM weapons WHERE dmg IS NOT NULL")
    weapons_list = cursor.fetchall()
    for weapon in weapons_list:
        if(weapon[1] == None):
            continue
        if(weapon[1] == '🎆'):
            continue
        weap_id = int(weapon[0])
        if (weap_id >= 5000 and weap_id < 6000) or (weap_id >= 9000 and weap_id < 10000):
            continue
        # Check weapon range
        if ignore_events:
            if weap_id < 3 or weap_id > 48:
                continue

        level = max(melee_level,range_level,mage_level)
        level = melee_level if weapon[1] == '⚔️' else level
        level = range_level if weapon[1] == '🏹' else level
        level = mage_level if weapon[1] == '🔮' else level
        
        if (not ignore_meleelevels) and (weapon[1] == '⚔️'):
            if int(weapon[5]) > level:
                continue

        if (not ignore_rangelevels) and (weapon[1] == '🏹'):
            if int(weapon[5]) > level:
                continue
        
        if (not ignore_magelevels) and (weapon[1] == '🔮'):
            if int(weapon[5]) > level:
                continue
        
        dmg = get_dmg(level,weapon,weakness,resist,boss_type)
        query = f"""INSERT OR REPLACE INTO best_weap VALUES("{weapon[0]}","{weapon[1]}","{weapon[2]}","{dmg}","{weapon[4]}")"""
        cursor.execute(query)
    
    cursor.execute(f"SELECT * FROM best_weap ORDER BY dmg DESC")
    top_five = cursor.fetchmany(5)
    cursor.execute("DROP TABLE best_weap")
    db.close()
    return top_five

""" === EXPORT DATABASE === """

def export_attack_csv(database, query=""):
    db = sqlite3.connect(database)
    df = pd.read_sql_query(f"""SELECT * FROM attack_data {query}""", db)
    df.to_csv(get_local_object("kotd_attacks.csv"))
    db.close()
