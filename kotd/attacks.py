"""

Functions to clean raw data into something nice

"""

import os
import sqlite3
import praw

# Database file location
script_dir = os.path.abspath(os.path.dirname(__file__))
kotd_db = os.path.join(script_dir, "kotd.db")

# Fetches all attacks in the database and stores them in attacks_list
def get_attacks_from_raw(bossid):
    attacks_list = []
    print(f"Fetching all attacks on {bossid} found in database. . .")
    db = sqlite3.connect(kotd_db)
    cursor = db.cursor()
    try:
        cursor.execute(f"""SELECT * FROM raw_bot_comments WHERE (boss_id = "{bossid}" AND body LIKE "%Damage Breakdown%")""")
        attacks_list = cursor.fetchall()
        print(f"Successfully fetched all attacks on {bossid} from database.")
    except:
        print(f"ERROR: get_attacks failed.")
    db.close()
    return attacks_list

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
    
    # Gets time when comment was sent
    time = comment.created_utc

    # Returns tuple of (author, team, time_sent)
    return user, flair, time
    
# Cleans up attack body into a nice list of data
def clean_attack_body(body):
    body = body.lower()

    body = body.replace("boss hp remaining!","BossHP")
    body = body.replace("hp remaining"," HPLeft")
    body = body.replace(" (*shattered*)","")
    body = body.replace(" xp","_xp")

    # Replaces all variants of Magic
    body = body.replace("magic_xp","mage_xp").replace("✨","🔮").replace("🪄","🔮")

    # Replaces all variants of Ranged
    body = body.replace("ranged","range")

    # Formats into a list to work through
    body = body[body.find("damage breakdown"):body.find(" HP Left")]
    body = body.replace("\n","").replace(":-","").replace("**","").replace("+","").replace("damage","|").split("|")
    attacks = []
    [attacks.append(line) for line in body if ((line != '') & (line != '\u200e'))]

    return attacks[2:]

# Returns a tuple (true, weapon) if there is a weapon in the list.
def return_weaponline(attack:list):
    emojis = ['🎆','⚔️','🔮','🏹']
    for item in attack:
        if 'xp' in item:
            continue
        
        for emoji in emojis:
            if emoji in item:
                return item
    return None

# Returns damage and weapon name of weapon line
def return_weapon(attack:list):
    weapon_line = return_weaponline(attack)
    if weapon_line != None:
        weapon_line = weapon_line.split(" ")
        damage = weapon_line[1]
        weapon = " ".join(weapon_line[2:])
        return weapon, damage
    # Else
    return None, None

# Extract subData if found in mainData
def extract_subData(data:list, subdata:list):
    for item in data:
        for substring in subdata:
            if substring in item:
                return item
                break
    return None

# Extracts a specified index if a SubData is found
def extract_by_index(data:list, subdata:list, index:list):
    extract = extract_subData(data, subdata)
    try:      
        extract = extract.split(" ")
        return extract[index[0]]
    except:
        return None

# Cleans all the attack data into a nice dictionary
def get_attack(reddit:praw.Reddit, raw_comment:tuple):
    # Unpacks the Tuple & Grabs Parent Information
    bossid, commentid, parentid, body = raw_comment
    user, flair, time = get_User(reddit,parentid)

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
        "boss_hp_left": extract_by_index(attack,["HPLeft"],[0]),
        "unix": time,
        "bossid": bossid,
        "commentid": commentid,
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