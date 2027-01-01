import cards
from ocgcore import Location
from openings import FILLER, SEVENTEEN_TURNS
from table import IllegalMove, Table

DECK_SIZE = 40
SPELL_COUNTER = 0x1


class Duel(Table):
    def __init__(self, engine, opening=SEVENTEEN_TURNS):
        owner = 0 if opening.goes_first else 1
        super().__init__(engine, engine.create_duel(), owner)
        self.opening = opening
        self.actions = 0
        self.picks = []
        filler = engine.vanilla_monsters(DECK_SIZE, excluded=cards.GEMINI_ELF)
        spare = iter(filler)
        stacked = [next(spare) if code is FILLER else code for code in opening.deck]
        decks = {owner: [*stacked, *spare][:DECK_SIZE], 1 - owner: filler}
        for player, deck in decks.items():
            # the last card added is the top of the deck
            for code in reversed(deck):
                engine.add_card(self.handle, player, code, Location.DECK)
        self.start()

    # state inspection, used by tests only, never by the controller

    def spell_counters(self):
        return self.card(cards.MARIONETTE, Location.MZONE).counters.get(SPELL_COUNTER, 0)

    def marionette_attack(self):
        return self.card(cards.MARIONETTE, Location.MZONE).attack

    def polymerizations_in_hand(self):
        return self.codes_in(Location.HAND).count(cards.POLYMERIZATION)

    def position(self):
        """The triple (L, S, k) of the paper."""
        return self.life_points(), self.spell_counters(), self.polymerizations_in_hand()

    def can_gain_life(self):
        return self.can_activate(cards.FLINT_LOCK, cards.GIVE_FLINT)

    def can_excavate(self):
        return self.can_activate(cards.EXCAVATION)

    # what the controller is allowed to see: whether moves E and R are legal

    def can_pay_life(self):
        return self.can_activate(cards.MONSTER_EYE)

    def can_remove_counters(self):
        return self.can_activate(cards.MARIONETTE)

    # the moves

    def gain_life(self):
        """Move G: Flint passes to the other Flint Lock, +1000 LP."""
        self.play(cards.FLINT_LOCK, [cards.FLINT_LOCK], cards.GIVE_FLINT)

    def pay_life(self):
        """Move E: pay 1000 LP to take back a Polymerization."""
        self.play(cards.MONSTER_EYE, [cards.POLYMERIZATION])

    def excavate(self, target=cards.EXCAVATION):
        """Move X: discard both Polymerizations to swap the two Excavations, +1 Spell Counter."""
        self.play(cards.EXCAVATION, [cards.POLYMERIZATION, target])

    def remove_counters(self):
        """Move R: remove 2 Spell Counters aiming at the indestructible Magical Broker."""
        self.play(cards.MARIONETTE, [cards.BROKER])

    def attack_directly(self):
        """Move A: attack with Magical Marionette."""
        self.attack(cards.MARIONETTE)

    # the opening

    def set_up(self):
        """Play the opening up to position P; the opponent only passes."""
        self.opening.play(self)

    def tribute_summon(self, code, tribute):
        self.picks = [tribute]
        self.summon(code)

    def pendulum_summon(self, scale, codes):
        """Special Summon the listed monsters from the hand; scale is the card in the left Pendulum Zone."""
        self.picks = list(codes)
        self.special_summon(scale)

    def choose_cards(self, prompt):
        wanted = self.picks.pop(0)
        chosen = [index for index, option in enumerate(prompt.options) if option.code == wanted]
        if len(chosen) < prompt.minimum:
            raise IllegalMove(f"card {wanted} is not a legal choice")
        return chosen[:prompt.minimum]

    def choose_card(self, prompt):
        if not self.picks:
            return None
        wanted = self.picks.pop(0)
        chosen = [index for index, option in enumerate(prompt.options) if option.code == wanted]
        if not chosen:
            raise IllegalMove(f"card {wanted} is not a legal choice")
        return chosen[0]

    def play(self, code, picks=(), effect=None):
        """Activate a card; picks lists the card chosen at each following prompt, in order."""
        self.picks = list(picks)
        self.activate(code, effect)
        self.actions += 1
        if self.picks:
            raise IllegalMove(f"card {code} never asked for {self.picks}")
