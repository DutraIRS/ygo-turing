import argparse
from pathlib import Path

from assembly import parse
from controller import run
from duel import Duel
from engine import Engine
from openings import SEVENTEEN_TURNS, TWO_TURNS
from table import IllegalMove
from translator import Translator

CARDS_PLAYED = {
    "G": "Flint Lock passes Flint to the other Flint Lock; Morale Boost gives 1000 LP",
    "E": "Monster Eye: pay 1000 LP, Polymerization returns to the hand",
    "X": "Magical Stone Excavation: discard both Polymerizations, take back the other Excavation",
    "R": "Magical Marionette removes 2 Spell Counters, aiming at Magical Broker",
    "A": "Magical Marionette attacks directly",
}


def arguments():
    parser = argparse.ArgumentParser(description="Play an assembly program as one turn of a Yu-Gi-Oh! duel.")
    parser.add_argument("program", type=Path, help="assembly file")
    parser.add_argument("inputs", nargs="*", help="initial register values, such as a=1 b=2")
    parser.add_argument("--watch", action="append", help="label to report at; default: every label of the program")
    parser.add_argument("--cards", action="store_true", help="print every card as it is played")
    parser.add_argument("--moves", action="store_true", help="print the ygo-lang controller and stop")
    parser.add_argument("--turn2", action="store_true", help="reach the position on turn 2 instead of turn 17")
    parser.add_argument("--data", type=Path, default=Path("data"), help="directory with the engine and card data")
    return parser.parse_args()


def exponent(value, prime):
    found = 0
    while value and value % prime == 0:
        value, found = value // prime, found + 1
    return found


def describe(duel, primes):
    """Counter and register values encoded by the board."""
    life, spell_counters, _ = duel.position()
    a, b = spell_counters // 2, (life - 500) // 4000
    board = f"{spell_counters} Spell Counters, {life} LP"
    if not primes:
        return f"a = {a}, b = {b} ({board})"
    registers = ", ".join(f"{name} = {exponent(a, prime)}" for name, prime in primes.items())
    return f"{registers} (a = {a}, b = {b}; {board})"


def main():
    options = arguments()
    translator = Translator()
    original = options.program.read_text(encoding="utf-8")
    values = {name: int(value) for name, _, value in (item.partition("=") for item in options.inputs)}
    source = translator.load(original, values)
    primes = translator.primes(source)
    controller = translator.to_moves(translator.lower(source) if primes else source)
    if options.moves:
        print(controller, end="")
        return
    watched = set(options.watch or (line.label for line in parse(original)))

    def report_label(label):
        if label in watched:
            print(f"{label}: {describe(duel, primes)}")

    def report_move(move):
        if options.cards:
            life, spell_counters, in_hand = duel.position()
            print(f"  {move}  {CARDS_PLAYED[move]}  [{life} LP, {spell_counters} Spell Counters, {in_hand} in hand]")

    opening = TWO_TURNS if options.turn2 else SEVENTEEN_TURNS
    with Engine(options.data) as engine, Duel(engine, opening) as duel:
        duel.set_up()
        choices_before = duel.opponent_choices
        try:
            won = run(duel, controller, report_label, report_move)
        except IllegalMove as error:
            print(f"stopped: {error}")
            return
        attack = f"Magical Marionette attacks for {duel.marionette_attack()}"
        outcome = f"{attack}, player 1 wins the duel on turn {duel.turn}" if won else "no win"
        print(f"halted: {outcome} after {duel.actions} card activations")
        print(f"player 2 was offered {duel.opponent_choices - choices_before} choices during the turn")


if __name__ == "__main__":
    main()
