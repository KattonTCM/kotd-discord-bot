import discord
from discord import app_commands
from discord.ext import commands

import os

import settings
logger = settings.logging.getLogger("bot")

# Some Variables
intents = discord.Intents.all()

INIT_EXTENSIONS = [
    "cogs.test",
]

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
        # Load all cogs
        for filename in os.listdir("./cogs"):
            try:
                if filename.endswith(".py"):
                    await self.load_extension(f"cogs.{filename[:-3]}")
                    logger.info(f"Successfully loaded {filename}")
            except Exception as e:
                print(f'Failed to load extension: {filename}\n {type(e).__name__}: {e}')
        
        await self.tree.sync()

    async def on_message(self, message):
        if message.author.bot:
            return
        await self.process_commands(message)
        ctx = await self.get_context(message)
    
    async def close(self):
        await super().close()
        await self.session.close()

    def run(self):
        super().run(self.token,root_logger=True)

bot = StinkyBot()

@bot.command()
async def reload(ctx):
    author_id = int(ctx.message.author.id)
    guild = discord.Object(id=ctx.guild.id)
    if(author_id != settings.KAT_ID & author_id != settings.EEL_ID):
        await ctx.send(f"Sync Failed: Not the owner of the Bot")
        return
    reply = await ctx.send(f'Attempting to reload all commands for {ctx.guild.name}.')
    
    for filename in os.listdir("./cogs"):
        try:
            if filename.endswith(".py"):
                await bot.reload_extension(f"cogs.{filename[:-3]}")
                logger.info(f"Successfully reloaded {filename} for {ctx.guild.name}")
        except Exception as e:
            print(f'Failed to reload extension for {ctx.guild.name}: {filename}\n {type(e).__name__}: {e}')

    await bot.tree.sync(guild=guild)
    await reply.edit(content=f"Sucessfully reloaded all commands for {ctx.guild.name}.")

if __name__ == '__main__':
    bot.run()