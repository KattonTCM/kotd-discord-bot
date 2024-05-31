import discord
from discord.ext import commands

import settings

# Intents
intents = discord.Intents.all()

class StinkyBot(commands.Bot):
    def __init__(self):
        # Initialize commands.Bot stuff
        super().__init__(command_prefix="!",intents=intents)

        # Initialize some cool variables
        self.token = settings.TOKEN
        self.bot_id = settings.BOT_ID

    
    async def on_ready(self):
        print('Logged in as...')
        print(f'Username: {self.user.name}')
        print(f'ID: {self.user.id}')
        print('------')
    
    def run(self):
        super().run(self.token)

if __name__ == '__main__':
    bot = StinkyBot()
    bot.run()