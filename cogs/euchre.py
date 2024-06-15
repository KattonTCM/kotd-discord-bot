import discord
from discord import app_commands as apc
from discord.ext import commands

from enum import Enum
import random

import settings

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
        super().__init__(timeout=60)
        self.current_page = 0
        self.first = self.children[0]
        self.prev = self.children[1]
        self.next = self.children[2]
        self.last = self.children[3]
        self.first.disabled = True
        self.prev.disabled = True

        """
        Set up the pages for the Game Rules UI
        """

        overview = discord.Embed(title="Overview",
                      description="Euchre is a popular card game in Michigan.\n\n**The Objective**\nThe game is played with four players divided into teams of two. The main goal is to be the first team to reach a score (usually 10) by winning tricks.")

        setup = discord.Embed(title="Setup",
                      description="**The Deck**\nEuchre uses a special deck of 24 cards. It's made up of the 9, 10, Jack, Queen, King, and Ace of each suit.\n\n**The Dealer**\nThe initial dealer is chosen randomly. The dealer in the next round is the player to the dealer's left.\n\n**Dealing**\nEach player will receive five cards in  alternating batches of 3 and 2. Four cards will remain in the deck after dealing. The next card in the pack will be the upcard.")

        making_trump = discord.Embed(title="Making Trump",
                      description="During this phase, the trump suit is determined.\n\n**Round One**\nThe suit of the *upcard* is used to propose a *trump* suit. Players can *order up* (select the suit of the upcard to be the trump suit) or *pass*, starting with the player on the dealer's left. If any player orders up, the upcard's suit becomes trump and the dealer can replace one of their own cards with the upcard.\n\n**Round Two**\nIf all players pass during the first round, there is a second round of *making*. In this round, the upcard's suit is rejected and cannot be ordered up. Instead, a player may *order up* any other. The dealer cannot pick up the upcard during this round.\nNote: If *making* reaches the dealer during the second round, *screw the dealer* is invoked and the dealer must order up a suit other than the rejected suit.")

        trick_taking = discord.Embed(title="Trick Taking",
                      description="Once trump has been determined, five *tricks* are played. For each trick, players take turns playing cards. The player who played the highest card *takes* the trick.\n\nDuring each trick, the player who plays first is called the *leader*. For the first trick, the player to the dealer's left leads.\n\nAt the beginning of each trick, the leader leads a card. This card is the lead card and determines the led suit. Each player must *follow suit* if they are able. Otherwise, they can play any other card.\n\nA trick is won by the player who played the highest valued card. The winner of the trick leads the next one.")

        scoring = discord.Embed(title="Scoring",
                      description="The team that takes the majority of tricks receives points for that hand.\n\nIf the team that ordered up trump takes 3 or 4 tricks, they earn 1 point.\n\nIf the team that ordered up trump takes all 5 tricks, they earn 2 points. This is called a *march*.\n\nIf the team that did not order up takes 3, 4 or 5 tricks, they earn 2 points. This is called *euchred*.")
        
        cardvalue = discord.Embed(title="Card Values",
                      description="In this version of Euchre, cards are ordered by rank (A > K > Q > J > 10 > 9), with ties broken by suit (♦️>♣️>♥️>♠️).\n\n**Trump Suit**\nIf a *trump suit* is present, all trump cards are more valuable than non-trump cards. So, a 9 of a trump suit will beat an Ace of a non-trump suit. Additionally, two special cards take on a different value than normal.\n`Right Bower`: The Jack of the trump suit. This becomes the most valuable card in the game.\n`Left Bower`: The Jack of the same color suit as trump. This card's suit is considered trump. This becomes the second most valuable card in the game.\n\n**Led Suit**\nThe led suit is determined by the suit of the lead card. If present, all cards of the led suit are more valuable than all non-trump-suit, non-led-suit cards.\nNote: It is possible for the trump suit and led suit to be the same.")
        
        self.pages = [overview, setup, making_trump, trick_taking, scoring, cardvalue]

        for embed in self.pages:
            embed.set_author(name="Euchre Rules")
            embed.set_footer(text=f"Page {1 + self.pages.index(embed)} / {len(self.pages)}")     
     
    async def on_timeout(self) -> None:
        for item in self.children:
            item.disabled = True
        await self.response.edit(view=self)

    @discord.ui.button(label="FIRST", style=discord.ButtonStyle.primary)
    async def first(self, interaction:discord.Interaction, button: discord.ui.Button):
        self.current_page = 0
        self.first.disabled = True
        self.prev.disabled = True
        self.next.disabled = False
        self.last.disabled = False
        await interaction.response.edit_message(view=self, embed=self.pages[self.current_page])
    
    @discord.ui.button(label="PREV", style=discord.ButtonStyle.primary)
    async def prev(self, interaction:discord.Interaction, button: discord.ui.Button):
        self.current_page -= 1
        if self.current_page == 0:
            self.first.disabled = True
            self.prev.disabled = True
        self.next.disabled = False
        self.last.disabled = False
        await interaction.response.edit_message(view=self, embed=self.pages[self.current_page])

    @discord.ui.button(label="NEXT", style=discord.ButtonStyle.primary)
    async def next(self, interaction:discord.Interaction, button: discord.ui.Button):
        self.current_page += 1
        if self.current_page == len(self.pages) - 1:
            self.next.disabled = True
            self.last.disabled = True
        self.first.disabled = False
        self.prev.disabled = False
        await interaction.response.edit_message(view=self, embed=self.pages[self.current_page])
    
    @discord.ui.button(label="LAST", style=discord.ButtonStyle.primary)
    async def last(self, interaction:discord.Interaction, button: discord.ui.Button):
        self.current_page = len(self.pages) - 1
        self.first.disabled = False
        self.prev.disabled = False
        self.next.disabled = True
        self.last.disabled = True
        await interaction.response.edit_message(view=self, embed=self.pages[self.current_page])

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
    """
    Cog for Playing a Game of Euchre.
    """
    def __init__(self, bot):
        self.bot = bot

    euchre = MyGroup(name='euchre',description='Commands relating to popular Michigan card game, Euchre.')

    @euchre.command(name="rules", description="wtf is euchre?")
    @apc.check(is_bot_owner)
    async def rules(self, interaction:discord.Interaction):
        """
        EFFECTS: Replies to interaction with embed of mini Euchre Rulebook.
        Includes buttons to flip to a different page.
        """
        view = GameRules()
        await interaction.response.send_message(embed=view.pages[0], view=view)
        view.response = await interaction.original_response()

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
