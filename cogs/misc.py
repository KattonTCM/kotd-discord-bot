import discord
from discord import app_commands as apc
from discord.ext import commands

import random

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

    @apc.command(name="ship",description="Ship rating from me!")
    @apc.describe(one="First thing you want to ship", two="Second thing you want to ship.")
    async def ship(self, interaction:discord.Interaction, one:str, two:str):
        seed = sum(ord(c) for c in one)**2 * sum((ord(c)) for c in two)**2
        random.seed(seed)
        quotes = [
            "Totally Impossible!",
            "Mortal Enemies!",
            "Totally Friend-Zoned!",
            "No Future Together!",
            "Obligatory Friends!",
            "Pretty Good Friends!",
            "Drinking Buds!",
            "Besties!",
            "Perfect Pair!",
            "Star-Crossed!",
            "Match Made in Heaven!"
        ]
        if one == two:
            compatability = 99999
            quote = "Self Love is the Best!"
        else:
            compatability = random.randint(0,100)
            quote = quotes[int((compatability + 5)/10)]
        shipname = one[:int(len(one) / 2)] + two[int(len(two) / 2):]
        
        output = f"""Checking for compatibility between **{one}** and **{two}**\n˚₊✧ ‧₊˚⊹\nResult:  **`{compatability}% compatible`**"""
        embed = discord.Embed(description=output,
                        colour=0xffaad5)
        embed.set_author(name=shipname)
        embed.set_footer(text=quote)
        await interaction.response.send_message(embed=embed)


async def setup(bot):
    await bot.add_cog(Misc(bot))