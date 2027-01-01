import cards
from ocgcore import Location
from table import IllegalMove, Table

# draw order of the 13 cards that matter; one legal shuffle among many
DRAW_ORDER = (
    cards.GEMINI_ELF, cards.MARIONETTE, cards.FLINT_LOCK, cards.FLINT_LOCK, cards.MONSTER_EYE,
    cards.BROKER, cards.MORALE_BOOST, cards.RED_MEDICINE, cards.FLINT, cards.EXCAVATION,
    cards.EXCAVATION, cards.POLYMERIZATION, cards.POLYMERIZATION,
)
SUMMON_ORDER = DRAW_ORDER[:6]
DECK_SIZE = 40
FULL_HAND = 7
SPELL_COUNTER = 0x1
# Flint Lock has two effects; only the second one, "give Flint away", is unlimited
GIVE_FLINT = 1


class Duel(Table):
    def __init__(self, engine):
        super().__init__(engine, engine.create_duel())
        self.actions = 0
        self.picks = []
        filler = engine.vanilla_monsters(DECK_SIZE, excluded=cards.GEMINI_ELF)
        decks = ([*DRAW_ORDER, *filler[:DECK_SIZE - len(DRAW_ORDER)]], filler)
        for player, deck in enumerate(decks):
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
        return self.can_activate(cards.FLINT_LOCK, GIVE_FLINT)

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
        self._play(cards.FLINT_LOCK, [cards.FLINT_LOCK], GIVE_FLINT)

    def pay_life(self):
        """Move E: pay 1000 LP to take back a Polymerization."""
        self._play(cards.MONSTER_EYE, [cards.POLYMERIZATION])

    def excavate(self, target=cards.EXCAVATION):
        """Move X: discard both Polymerizations to swap the two Excavations, +1 Spell Counter."""
        self._play(cards.EXCAVATION, [cards.POLYMERIZATION, target])

    def remove_counters(self):
        """Move R: remove 2 Spell Counters aiming at the indestructible Magical Broker."""
        self._play(cards.MARIONETTE, [cards.BROKER])

    def attack_directly(self):
        """Move A: attack with Magical Marionette."""
        self.attack(cards.MARIONETTE)

    def set_up(self):
        """Play the opening turns up to position P; the opponent only passes."""
        for code in SUMMON_ORDER:
            self.summon(code)
            self.end_turn()
        while len(self.codes_in(Location.HAND)) < FULL_HAND:
            self.end_turn()
        self._play(cards.MORALE_BOOST)
        self._play(cards.RED_MEDICINE)
        self._play(cards.FLINT, [cards.FLINT_LOCK])
        # no second Excavation in the Graveyard yet, so the first one takes back a Polymerization
        self.excavate(cards.POLYMERIZATION)
        self.pay_life()
        self.excavate()

    def choose_cards(self, prompt):
        wanted = self.picks.pop(0)
        chosen = [index for index, option in enumerate(prompt.options) if option.code == wanted]
        if len(chosen) < prompt.minimum:
            raise IllegalMove(f"card {wanted} is not a legal choice")
        return chosen[:prompt.minimum]

    def _play(self, code, picks=(), effect=None):
        """Activate a card; picks lists the card chosen at each following prompt, in order."""
        self.picks = list(picks)
        self.activate(code, effect)
        self.actions += 1
        if self.picks:
            raise IllegalMove(f"card {code} never asked for {self.picks}")
