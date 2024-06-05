import discord
from discord import app_commands
from discord.ext import commands

import settings
logger = settings.logging.getLogger("bot")

# Some Variables
intents = discord.Intents.all()

INIT_EXTENSIONS = [
    "cogs.test",
]

bot = commands.Bot(command_prefix="!",intents=intents)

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
        logger.info(f"\nLogged in as...\nUser: {self.user.name}\nID: {self.user.id}")
        print('------')
    
    async def setup_hook(self) -> None:
        # Load all extensions
        for extension in INIT_EXTENSIONS:
            try:
                await self.load_extension(extension)
            except Exception as e:
                print(f'Failed to load extension: {extension}\n {type(e).__name__}: {e}')
        
        await self.tree.sync()
      
    async def on_message(self, message):
        if message.author.bot:
            return
        print(f"Message recieved: {message.author.name}")
        await self.process_commands(message)
        ctx = await self.get_context(message)

    async def close(self):
        await super().close()
        await self.session.close()

    def run(self):
        super().run(self.token,root_logger=True)
        

if __name__ == '__main__':
    bot = StinkyBot()
    bot.run()