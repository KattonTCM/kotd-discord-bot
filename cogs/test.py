import discord
from discord import app_commands
from discord.ext import commands

class Test(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
    

    @app_commands.command(name="echo",description="echoes back a message")
    async def echo(self, interaction: discord.Interaction, message:str):
        await interaction.channel.send(message)
        await interaction.response.send_message("Echoed successfully", ephemeral=True)

async def setup(bot):
    await bot.add_cog(Test(bot))
    
    print("Loaded cog test successfully.")