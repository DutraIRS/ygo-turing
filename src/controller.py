from assembly import ProgramError, parse
from duel import Duel
from table import FIRST_PLAYER

MOVES = {
    "G": Duel.gain_life,
    "E": Duel.pay_life,
    "X": Duel.excavate,
    "R": Duel.remove_counters,
    "A": Duel.attack_directly,
}
TESTS = {"E?": Duel.can_pay_life, "R?": Duel.can_remove_counters}
JUMP = "goto"


def ignore(*_):
    pass


def checked(lines):
    labels = {line.label for line in lines}
    for line in lines:
        head, *operands = line.words
        if head in TESTS or head == JUMP:
            if len(operands) != 1 or operands[0] not in labels:
                raise ProgramError(f"bad jump: {' '.join(line.words)}")
        elif not set(line.words) <= set(MOVES):
            raise ProgramError(f"unknown move in: {' '.join(line.words)}")
    return lines


def run(duel, source, on_label=ignore, on_move=ignore, limit=None):
    """
    Play a ygo-lang controller on a duel that stands at position P.

    The controller sees the duel only through the two legality tests.
    Returns whether it won; limit bounds the number of lines executed.
    """
    lines = checked(parse(source))
    index_of = {line.label: index for index, line in enumerate(lines) if line.label}
    index, executed = 0, 0
    while index < len(lines) and duel.winner is None and executed != limit:
        line = lines[index]
        if line.label:
            on_label(line.label)
        index, executed = index + 1, executed + 1
        match line.words:
            case (test, target) if test in TESTS:
                if not TESTS[test](duel):
                    index = index_of[target]
            case (word, target) if word == JUMP:
                index = index_of[target]
            case moves:
                for move in moves:
                    MOVES[move](duel)
                    on_move(move)
    return duel.winner == FIRST_PLAYER
