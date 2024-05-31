import discord
from discord.ext import commands
import settings

# Some Variables
intents = discord.Intents.all()

# Helper Functions

class StinkyBot(commands.Bot):
    def __init__(self):
        # Initialize commands.Bot stuff
        super().__init__(command_prefix="!",intents=intents)

        # Initialize some cool variables
        self.token = settings.TOKEN
        self.bot_id = settings.BOT_ID
    
    async def on_ready(self):
        """
        Prints some statements when the bot goes online.
        """
        print('Logged in as...')
        print(f'Username: {self.user.name}')
        print(f'ID: {self.user.id}')
        print('------')
    
    async def close(self):
        await super().close()
        await self.session.close()

    def run(self):
        super().run(self.token)

if __name__ == '__main__':
    bot = StinkyBot()
    bot.run()