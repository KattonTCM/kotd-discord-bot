"""

Boss class & methods. Initializes bot_raw_comments for boss in database.
Plus some other functions related to getting bosses.

"""

import os
import sqlite3
import praw
import re

import attacks

# Database file location
script_dir = os.path.abspath(os.path.dirname(__file__))
kotd_db = os.path.join(script_dir, "kotd.db")


class Boss:
    # Initializes a boss by getting raw comments and exporting to kotd db
    def __init__(self, reddit:praw.Reddit, bossID):
        self.reddit = reddit
        self.bossid = bossID
        self.botcomments = []

        # Database information
        self.db = sqlite3.connect(kotd_db)
        self.cursor = self.db.cursor()

        self.get_rawBotComments()
        self.export_rawBotComments()
    
    def __del__(self):
        self.db.close()


    # Retrieves raw_botcomments from reddit.
    # Formatted (boss_id, comment_id, parent_id, body)
    def get_rawBotComments(self):
        print(f"Retrieving raw bot comments from {self.bossid}. . .")
        # Retrieving comments through praw
        submission = self.reddit.submission(id=self.bossid)
        submission.comment_sort = "new"
        submission.comments.replace_more(limit=None)
        for comment in submission.comments.list():
            # Only process comments made by the bot
            if comment.is_submitter:
                user, flair, time = get_User(self.reddit, comment.parent_id)
                comment_info = (self.bossid, comment.id, comment.parent_id, comment.body, user, flair, time)
                self.botcomments.append(comment_info)
        print(f"Finished retrieving raw bot comments from {self.bossid}.")

    # Exports raw_botcomments list into sqlite db
    def export_rawBotComments(self):
        print(f"Exporting raw bot comments to {kotd_db}. . .")
        self.cursor.execute("""CREATE TABLE IF NOT EXISTS raw_bot_comments(
                        boss_id       TEXT,
                        comment_id    TEXT UNIQUE, 
                        parent_id     TEXT, 
                        body          TEXT,
                        user          INT,
                        flair         TEXT,
                        unix          INT
                        )""")
        
        # Add all botcomments to the db
        for reply in self.botcomments:
            self.cursor.execute(f"""INSERT OR IGNORE INTO raw_bot_comments VALUES("{reply[0]}","{reply[1]}","{reply[2]}","{reply[3]}","{reply[4]}","{reply[5]}","{reply[6]}")""")

        self.db.commit()
        print(f"Finished exporting raw bot comments of {self.bossid}.")

    # Exports attack_data into sqlite db
    def export_cleanedAttacks(self):
        print(f"Exporting cleaned attacks to {kotd_db}. . .")
        self.cursor.execute("""CREATE TABLE IF NOT EXISTS attack_data(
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
        
        # Adds all bot attack summaries to db
        for attack_comment in attacks.get_attacks_from_raw(self.bossid):
            attack = attacks.get_attack(self.reddit, attack_comment)
            print(f"Working on {attack["comment_id"]}. . .")
            keys = ", ".join(attack.keys())
            placeholders = ':'+', :'.join(attack.keys())
            query = f"""INSERT OR IGNORE INTO attack_data ({keys}) VALUES ({placeholders})"""
            self.cursor.execute(query,attack)
            self.db.commit()
        
        print(f"Finished exporting cleaned attacks of {self.bossid}.")

def get_Bosses(reddit:praw.Reddit,limit=10, alive=True)->list:
    print(f"Searching last {limit} bosses...")
    bosses = []
    kotd = reddit.subreddit('kickopenthedoor')
    if alive == True:
        for boss in kotd.new(limit=limit):
            # Bosses are alive if their flair is formatted [X/Y], where X and Y are numbers
            if re.search("[0-9+]/[0-9]+",boss.link_flair_text):
                bosses.append(boss.id)
    else:
        for boss in kotd.new(limit=limit):
            bosses.append(boss.id)
    print(f"Found {len(bosses)} Bosses.")
    return bosses

# Grabs user, flair, and time sent of the comment
def get_User(reddit:praw.Reddit, commentid):
    comment = reddit.comment(id=commentid)
    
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

    # Returns tuple of (author, team, time_sent)
    return user, flair, time