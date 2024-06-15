import discord
from discord import app_commands as apc
from discord.ext import commands

class Misc(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @apc.command(name="echo",description="echoes back a message")
    @apc.describe(message="Echo echo what?")
    async def echo(self, interaction: discord.Interaction, message:str):
        await interaction.channel.send(message.replace("@",""))
        await interaction.response.send_message("Echoed successfully", ephemeral=True)
    
    @apc.command(name="ping",description="pong")
    async def ping(self, interaction:discord.Interaction):
        await interaction.response.send_message(f'Pong! {round(self.bot.latency * 1000,2)}ms 🏓')

async def setup(bot):
    await bot.add_cog(Misc(bot))