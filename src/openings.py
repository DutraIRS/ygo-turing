from dataclasses import dataclass
from typing import Callable

import cards
from ocgcore import Location

FILLER = None  # a Normal Monster that is never played
FULL_HAND = 7
DESIRES_COST = 10


@dataclass(frozen=True)
class Opening:
    """A deck order for the owner of the machine and the play that leads to position P."""

    deck: tuple  # draw order of the cards that matter; one legal shuffle among many
    goes_first: bool
    play: Callable


def play_seventeen_turns(duel):
    """One Normal Summon per turn, then six activations on turn 17."""
    for code in SEVENTEEN_TURNS.deck[:6]:
        duel.summon(code)
        duel.end_turn()
    while len(duel.codes_in(Location.HAND)) < FULL_HAND:
        duel.end_turn()
    duel.play(cards.MORALE_BOOST)
    duel.play(cards.RED_MEDICINE)
    duel.play(cards.FLINT, [cards.FLINT_LOCK])
    # no second Excavation in the Graveyard yet, so the first one takes back a Polymerization
    duel.excavate(cards.POLYMERIZATION)
    duel.pay_life()
    duel.excavate()


def play_two_turns(duel):
    """The opponent passes turn 1; the owner builds the machine in the Main Phase of turn 2."""
    duel.summon(cards.LIBRARY)
    duel.play(cards.MORALE_BOOST)
    duel.play(cards.FLINT, [cards.LIBRARY])  # 9000 LP, enough for Ancient Leaf
    duel.play(cards.ANCIENT_LEAF)
    duel.play(cards.LIBRARY)  # a draw for every third Spell Card
    duel.play(cards.POT_OF_DESIRES)
    duel.play(cards.FIRE_OPAL_HEAD)
    duel.play(cards.FLASH_KNIGHT)
    duel.play(cards.LIBRARY)
    duel.pendulum_summon(
        cards.FIRE_OPAL_HEAD, [cards.FLINT_LOCK, cards.FLINT_LOCK, cards.MONSTER_EYE, cards.BROKER]
    )
    duel.play(cards.FLINT_LOCK, [cards.FLINT], cards.TAKE_FLINT)
    duel.gain_life()
    duel.play(cards.ANCIENT_LEAF)
    duel.gain_life()
    duel.gain_life()
    duel.play(cards.ANCIENT_LEAF)
    duel.excavate(cards.ANCIENT_LEAF)
    duel.play(cards.LIBRARY)
    duel.gain_life()
    duel.gain_life()
    duel.play(cards.ANCIENT_LEAF)
    duel.play(cards.DOUBLE_SUMMON)
    duel.pay_life()
    duel.pay_life()
    duel.excavate()
    duel.play(cards.LIBRARY)
    duel.tribute_summon(cards.MARIONETTE, cards.LIBRARY)
    duel.play(cards.RED_MEDICINE)
    # from (5500, 1, 0) to P = (8500, 5, 0)
    for _ in range(8):
        duel.gain_life()
    for _ in range(4):
        duel.pay_life()
        duel.pay_life()
        duel.excavate()
    for _ in range(3):
        duel.gain_life()


SEVENTEEN_TURNS = Opening(
    deck=(
        cards.GEMINI_ELF, cards.MARIONETTE, cards.FLINT_LOCK, cards.FLINT_LOCK, cards.MONSTER_EYE,
        cards.BROKER, cards.MORALE_BOOST, cards.RED_MEDICINE, cards.FLINT, cards.EXCAVATION,
        cards.EXCAVATION, cards.POLYMERIZATION, cards.POLYMERIZATION,
    ),
    goes_first=True,
    play=play_seventeen_turns,
)
TWO_TURNS = Opening(
    deck=(
        # hand on turn 2
        cards.LIBRARY, cards.MORALE_BOOST, cards.FLINT, cards.ANCIENT_LEAF, cards.POT_OF_DESIRES,
        cards.FIRE_OPAL_HEAD,
        # drawn by Ancient Leaf and by Royal Magical Library
        cards.FLASH_KNIGHT, cards.FLINT_LOCK, cards.FLINT_LOCK,
        *[FILLER] * DESIRES_COST,
        # drawn by Pot of Desires and by Royal Magical Library
        cards.MONSTER_EYE, cards.BROKER, cards.ANCIENT_LEAF,
        # drawn by the second and the third Ancient Leaf and by Royal Magical Library
        cards.ANCIENT_LEAF, cards.EXCAVATION, cards.POLYMERIZATION, cards.POLYMERIZATION, cards.EXCAVATION,
        # drawn by the recovered Ancient Leaf and by Royal Magical Library
        cards.DOUBLE_SUMMON, cards.MARIONETTE, cards.RED_MEDICINE,
    ),
    goes_first=False,
    play=play_two_turns,
)
