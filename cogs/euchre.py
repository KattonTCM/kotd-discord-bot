import discord
from discord import app_commands as apc
from discord.ext import commands

from enum import Enum
import random

#import settings

# Returns true is user is kat or eel
def is_bot_owner(interaction:discord.Interaction):
        userid = int(interaction.user.id)
        if userid == settings.KAT_ID or userid == settings.EEL_ID:
            return True
        return False

class MyGroup(apc.Group):
        ...

class GameRules(discord.ui.View):
    """
    discord.ui.view on the game rules of Euchre
    """

    def __init__(self):
        super().__init__()
        self.current_page = 0

        overview = discord.Embed(title="Overview",
                      description="words")
        overview.set_author(name="Euchre Rules")

        dealing = discord.Embed(title="Dealing",
                      description="words")
        dealing.set_author(name="Euchre Rules")

        making_trump = discord.Embed(title="Making Trump",
                      description="words")
        making_trump.set_author(name="Euchre Rules")

        trick_taking = discord.Embed(title="Trick Taking",
                      description="words")
        trick_taking.set_author(name="Euchre Rules")

        scoring = discord.Embed(title="Scoring",
                      description="words")
        scoring.set_author(name="Euchre Rules")
        
        self.pages = [overview, dealing, making_trump, trick_taking, scoring]
    
    async def disable_buttons(self):
        for item in self.children:
            item.disabled = True
        await self.message.edit(view=self)
     
    @discord.ui.button(label="FIRST", style=discord.ButtonStyle.primary)
    async def prev(self, interaction:discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message()


class PlayHand(discord.ui.View):
    """
    discord.ui.view on a player's hand.
    """
    
    def __init__(self, num_cards:int):
        super().__init__()
        self.num_cards = num_cards
        self.played = None
        for i in range(0, 5 - num_cards):
            self.remove_item(self.children[-1])   

    async def disable_buttons(self):
        for item in self.children:
            item.disabled = True
        await self.message.edit(view=self)

    @discord.ui.button(emoji="0️⃣", style=discord.ButtonStyle.grey)
    async def play_zero(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(content="Pretend you played card #0")
        self.played = 0
        self.stop()
        await self.disable_buttons()
    
    @discord.ui.button(emoji="1️⃣", style=discord.ButtonStyle.grey)
    async def play_one(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.message.edit(content="Pretend you played card #1")
        self.stop()
        await self.disable_buttons()

    @discord.ui.button(emoji="2️⃣", style=discord.ButtonStyle.grey)
    async def play_two(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.message.edit(content="Pretend you played card #2")
        self.stop()
        await self.disable_buttons()

    @discord.ui.button(emoji="3️⃣", style=discord.ButtonStyle.grey)
    async def play_three(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.message.edit(content="Pretend you played card #3")
        self.stop()
        await self.disable_buttons()

    @discord.ui.button(emoji="4️⃣", style=discord.ButtonStyle.grey)
    async def play_four(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.message.edit(content="Pretend you played card #4")
        self.stop()
        await self.disable_buttons()

class Euchre(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    euchre = MyGroup(name='euchre',description='Commands relating to popular Michigan card game, Euchre.')

    @euchre.command(name="game", description="Start a game of euchre?")
    @apc.check(is_bot_owner)
    async def game(self, interaction:discord.Interaction):
        view = PlayHand(1)
        await interaction.response.send_message(content="Pretend it's your turn. What do you do?",view=view, ephemeral=True)
        view.message = await interaction.original_response()
        await view.wait()
        print(view.played)

async def setup(bot):
    await bot.add_cog(Euchre(bot))

class Suit(Enum):
    SPADES      = 0
    HEARTS      = 1
    CLUBS       = 2
    DIAMONDS    = 3

class Rank(Enum):
    TWO     = 0
    THREE   = 1
    FOUR    = 2
    FIVE    = 3
    SIX     = 4
    SEVEN   = 5
    EIGHT   = 6
    NINE    = 7
    TEN     = 8
    JACK    = 9
    QUEEN   = 10
    KING    = 11
    ACE     = 12

class Card:
    def __init__(self, rank:str="TWO", suit:str='SPADES'):
        self.rank = Rank[rank].value
        self.suit = Suit[suit].value
    
    def __str__(self):
        return f"{Rank(self.rank).name.title()} of {Suit(self.suit).name.title()}"

    def __lt__(self, other):
        """
        EFFECTS: Returns true if lhs is lower value than rhs.
        Does not consider trump.
        """
        if (self.rank < other.rank):
            return True
        elif (self.rank == other.rank) and (self.suit < other.suit):
            return True
        return False

    def __le__(self, other):
        """
        EFFECTS: Returns true if lhs is lower value than rhs or the same card as rhs.
        Does not consider trump.
        """
        return (self < other) | (self == other)

    def __gt__(self, other):
        """
        EFFECTS: Returns true if lhs is higher value than rhs. 
        Does not consider trump.
        """
        if (self.rank > other.rank):
            return True
        elif (self.rank == other.rank) and (self.suit > other.suit):
            return True
        return False

    def __ge__(self, other):
        """
        EFFECTS: Returns true if lhs is higher value than rhs or the same card as rhs.
        Does not consider trump.
        """
        return (self > other) | (self == other)

    def __eq__(self, other):
        """
        EFFECTS: Returns true if lhs is same card as rhs.
        Does not consider trump.
        """
        if (self.rank == other.rank) and (self.suit == other.suit):
            return True
        return False

    def __ne__(self, other):
        """
        EFFECTS: Returns true if lhs is not the same card as rhs.
        Does not consider trump.
        """
        return not self == other

    def get_suit(self, trump:str) -> int:
        """
        EFFECTS: Returns the suit considering trump.
        """
        if self.is_left_bower(trump):
            return Suit[trump].value
        return self.suit

    def is_face_or_ace(self) -> bool:
        """
        EFFECTS: Returns true if card is a face card (Jack, Queen, King or Ace)
        """
        if (self.rank >= Rank["JACK"].value) & (self.rank <= Rank["ACE"].value):
            return True
        return False
    
    def is_right_bower(self, trump:str) -> bool:
        """
        EFFECTS: Returns true if card is the Jack of the trump suit
        """
        if (self.suit == Suit[trump].value) and (self.rank == Rank["JACK"].value):
            return True
        return False

    def is_left_bower(self, trump:str) -> bool:
        """
        EFFECTS: Returns true if card is the Jack of the next suit
        """
        if (self.suit == Suit_next(trump)) and (self.rank == Rank["JACK"].value):
            return True
        return False

    def is_trump(self, trump:str) -> bool:
        """EFFECTS: Returns true if the card is a trump card.  All cards of the trump suit are trump cards.  The left bower is also a trump card."""
        if (self.suit == Suit[trump].value) or (self.is_left_bower(trump)):
            return True

def Suit_next(suit:str) -> int:
    """
    EFFECTS: returns the next suit, which is the suit of the same color
    """
    suit = Suit[suit].value
    if suit == 0:
        return 2
    if suit == 1:
        return 3
    if suit == 2:
        return 0
    if suit == 3:
        return 1

def Card_less(lhs:Card, rhs:Card, trump:str, led_card:Card=None) -> bool:
    """
    EFFECTS: Returns true if a is lower value than b.  Uses trump (and led card if applicable) to determine order
    """

    # Case 1: Both cards are in the trump suit
    if (lhs.is_trump(trump)) and (rhs.is_trump(trump)):
        if (lhs.is_right_bower(trump)):
            return False
        elif (rhs.is_right_bower(trump)):
            return True
        elif (lhs.is_left_bower(trump)):
            return False
        elif (rhs.is_left_bower(trump)):
            return True
        else:
            return lhs.rank < rhs.rank
    
    # Case 2: lhs is in the trump suit and rhs is not.
    if (lhs.is_trump(trump)) and (not rhs.is_trump(trump)):
        return False
    
    # Case 3: rhs is in the trump suit and lhs is not
    if (not lhs.is_trump(trump)) and (rhs.is_trump(trump)):
        return True
    
    # Case 4: If the led suit exists
    if (led_card):
        led_suit = led_card.suit
        
        # Case 4.1: Both lhs and rhs are in the led suit
        if (lhs.get_suit(trump) == led_suit) and (rhs.get_suit(trump) == led_suit):
            return lhs.rank < rhs.rank
        
        # Case 4.2: lhs is in the led suit and rhs is not
        elif (lhs.get_suit(trump) == led_suit) and (not rhs.get_suit(trump) == led_suit):
            return False
        
        # Case 4.3: rhs is in the led suit and lhs is not
        elif (not lhs.get_suit(trump) == led_suit) and (rhs.get_suit(trump) == led_suit):
            return True
    
    # Case 5: Compare normally
    return lhs < rhs

class Pack:
    def __init__(self, pack_in:list=[]):
        self.cards = pack_in
        
        # Adds a standard Euchre Pack if no pack is inputted
        if len(self.cards) == 0:
            for suit in range(0,4):
                suit = Suit(suit).name
                for rank in range(7,13):
                    rank = Rank(rank).name
                    self.cards.append(Card(rank,suit))

        self.pack_size = len(self.cards)
        # Index of next card to be dealt
        self.next = 0

    def __str__(self):
        pack_str = ""
        for i in self.cards:
            pack_str += str(i) + '\n'
        return pack_str[:-1]

    def deal_one(self) -> None:
        """
        REQUIRES: cards remain in the Pack
        EFFECTS: Returns the next card in the pack and 
        increments the next index
        """
        assert not self.empty()
        self.next += 1
        return self.cards[self.next - 1]

    def reset(self) -> None:
        """
        EFFECTS: Resets next index to first card in the Pack
        """
        self.next = 0

    def shuffle_in(self) -> None:
        """
        EFFECTS: Shuffles the Pack and resets the next index. 
        Performs an "in" shuffle seven times.
        """
        for shuffle in range(0,7):
            shuffled_deck = []
            for i in range(0, int(self.pack_size / 2)):
                shuffled_deck.append(self.cards[i + 12])
                shuffled_deck.append(self.cards[i])
            self.cards = shuffled_deck
        
        self.reset()
    
    def shuffle_out(self) -> None:
        """
        EFFECTS: Shuffles the Pack and resets the next index. 
        Performs an "out" shuffle seven times.
        """
        for shuffle in range(0,7):
            shuffled_deck = []
            for i in range(0, int(self.pack_size / 2)):
                shuffled_deck.append(self.cards[i])
                shuffled_deck.append(self.cards[i + 12])
            self.cards = shuffled_deck
        
        self.reset()
    
    def shuffle_rand(self) -> None:
        """
        EFFECTS: Shuffles the Pack and resets the next index. 
        Does a random shuffle.
        """
        random.shuffle(self.cards)

    def empty(self) -> bool:
        """
        EFFECTS: returns true if there are no more cards left in the pack
        """
        if (self.next < self.pack_size):
            return False
        
        return True

class Player:
    MAX_HAND_SIZE = 5

    def __init__(self, name:str):
        self.name = name
        self.hand = []
    
    def __str__(self):
        return self.name

    def print_hand(self) -> None:
        """
        EFFECTS: prints the hand.
        """
        hand = []
        for card in self.hand:
            index = self.hand.index(card)
            hand.append(f"[{index}] {card}")
        return "\n".join(hand)

    def add_card(self, c:Card) -> None:
        """
        REQUIRES: player has less than the MAX_HAND_SIZE cards.
        EFFECTS: add card c to player's hand.
        """
        assert len(self.hand) < self.MAX_HAND_SIZE
        self.hand.append(c)
        self.hand.sort()

    def remove_card(self, i:int=None, c:Card=None) -> None:
        """
        REQUIRES: player has at least one card 
        and that c exists in the player's hand
        EFFECTS: removes card c from hand using
        either index or value.
        """
        assert len(self.hand) > 0
        if (c):
            self.hand.remove(c)
        elif (i):
            self.hand.pop(i)

class HumanPlayer(Player):
    def __init__(self, name):
        super().__init__(name)

class BotPlayer(Player):
    def __init__(self, name):
        super().__init__(name)

def Player_factory(name:str=None):
    """
    EFFECTS: Returns a Player object with the given name.
    If a name is not given, a Bot player will be returned.
    """
    if (name):
        return HumanPlayer(name)
    
    bot_name = ["Adi", "Barbara", "Chi-Chih", "Dabbala",
                 "Edsger", "Fran", "Gabriel", "Herb", 
                 "Ace", "Maverick", "Betsy", "Chip"]

    return BotPlayer(random.choice(bot_name))

if __name__ == "__main__":
    test = Pack()
    test.shuffle_in()
    print(test)
    
    p = Player("AAAA")
    for i in range(0,5):
        card = test.deal_one()
        p.add_card(card)

    print(p.print_hand())
    p.remove_card(c=Card("NINE","SPADES"))
    print(p.print_hand())
