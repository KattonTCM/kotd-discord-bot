import sqlite3
import os

script_dir = os.path.abspath(os.path.dirname(__file__))
kotd_db = os.path.join(script_dir, "kotd.db")

db = sqlite3.connect(kotd_db)

cursor = db.cursor()

def displayTable(cursor,table):
    data = cursor.execute(f"""SELECT * FROM {table}""")
    for row in data:
        print(row)

displayTable(cursor,"""raw_bot_comments WHERE user = "CottonTCM" """)
print("\n")
displayTable(cursor,"""attack_data WHERE user = "CottonTCM" """)
print("\n")
displayTable(cursor,"""raid_times WHERE boss_id = "1d9sc3b" """)