import os
from dotenv import load_dotenv

# Grabbing the Discord Token from ENV Variable.
load_dotenv(".env")
BOT_ID = os.getenv("BOT_ID")
TOKEN = os.getenv("DISCORD_TOKEN")