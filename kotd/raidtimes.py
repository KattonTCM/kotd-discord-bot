"""

Functions to create raidtimes

"""

import os
import sqlite3
import praw
import re

# There are some useful functions here, so I'm just stealing the code for that
import attacks

# Database file location
script_dir = os.path.abspath(os.path.dirname(__file__))
kotd_db = os.path.join(script_dir, "kotd.db")

db = sqlite3.connect(kotd_db)
cursor = db.cursor()

# Checks whether a boss is currently alive or dead.
def check_alive(reddit:praw.Reddit,bossID):
    flair = reddit.submission(id=bossID).link_flair_text
    if re.search("[0-9+]/[0-9]+", flair):
        return 1
    elif "Boss" in flair:
        return 0
    return -1

# Finds the time of kill using the sqlite database
def find_kill_time(reddit:praw.Reddit, bossID):
    if(check_alive(reddit, bossID) == 0):
        cursor.execute(f"""SELECT unix FROM attack_data WHERE (boss_id = "{bossID}" AND kill_bool = "1")""")
        return cursor.fetchone()[0]
    return None

# Gets all the bot replies within range
def get_replies_in_range(reddit:praw.Reddit, bossID, range:int):
    kill_time = find_kill_time(reddit, bossID)
    if(kill_time != None):
        start = kill_time - range
        end = kill_time + range
        cursor.execute(f"""SELECT * FROM raw_bot_comments 
                            WHERE (boss_id = "{bossID}" AND unix >= "{start}" AND unix <= "{end}")
                            ORDER BY unix ASC""")
        return cursor.fetchall()

# Format replies into something parsable by sqlite
def format_raid_times(fetched_times:list):
    min_time = fetched_times[0][6]
    formatted_times = []
    for row in fetched_times:
        time = (row[6]) - (min_time)
        user = row[4]
        flair = row[5]
        bossid = row[0]
        commentid = row[2]
        
        body = attacks.clean_attack_body(row[3])
        weap_name, weap_dmg = attacks.return_weapon(body)
        attk_type = attacks.extract_by_index(body,["xp"],0)
        total_dmg = attacks.extract_by_index(body,["total"],[0])
        hp_left = attacks.extract_by_index(body,["BossHP"],[0])

        formatted_times.append((bossid,commentid,time,user,flair,attk_type,total_dmg,weap_name,hp_left))
            
    return formatted_times

# Exports raidtimes to sqlite
def export_raid_times(formatted_times:list):
    print(f"Exporting raidtimes to {kotd_db}. . .")
    #try:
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
    
    for attack in formatted_times:
        cursor.execute(f"""INSERT OR IGNORE INTO raid_times VALUES("{attack[0]}","{attack[1]}","{attack[2]}","{attack[3]}","{attack[4]}","{attack[5]}","{attack[6]}","{attack[7]}","{attack[8]}")""")
    
    db.commit()
    print(f"Finished exporting raidtimes to {kotd_db}.")
    #except:
    #    print(f"ERROR: Could not export raidtimes to database.")

# Returns raidtimes as a list
def return_raid_times(boss_id):
    cursor.execute(f"""SELECT * FROM raid_times WHERE boss_id = "{boss_id}" """)
    return cursor.fetchall()