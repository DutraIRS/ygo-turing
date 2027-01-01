from itertools import count

from assembly import Line, ProgramError, parse, render

COUNTERS = ("a", "b")
DIRECTIVE = "registers"
ARITY = {"inc": 1, "dec": 2, "jmp": 1, "halt": 0}
OPERAND_SEPARATOR = ", "
COUNTERS_TO_WIN = 30

# ygo-lang: the moves of the paper and the sequences that realise each instruction
CONVERT = ("E", "E", "X")  # -2000 LP, +1 spell counter
BOOT = ("G",) * 2 + CONVERT * 5 + ("R",) * 5  # from position P to a = b = 0
HALT = (("G",) * 2 + CONVERT) * COUNTERS_TO_WIN + ("A",)
INCREMENT = {"a": ("G",) * 4 + CONVERT * 2, "b": ("G",) * 4}
DECREMENT = {"a": ("R",), "b": CONVERT * 2 + ("R",)}
TEST = {"a": "R?", "b": "E?"}  # the move that is illegal exactly when the counter is zero
JUMP = "goto"


def primes():
    found = []
    for candidate in count(2):
        if all(candidate % prime for prime in found):
            found.append(candidate)
            yield candidate


class Translator:
    """Translates between register assembly, two-counter assembly and ygo-lang."""

    def to_moves(self, source):
        """Two-counter assembly to the ygo-lang controller that plays it from position P."""
        moves = [Line(BOOT)]
        for line in self._checked(parse(source), COUNTERS):
            match line.words:
                case ("inc", counter):
                    moves.append(Line(INCREMENT[counter], line.label))
                case ("dec", counter, target):
                    moves += [Line((TEST[counter], target), line.label), Line(DECREMENT[counter])]
                case ("jmp", target):
                    moves.append(Line((JUMP, target), line.label))
                case ("halt",):
                    moves.append(Line(HALT, line.label))
        return render(moves)

    def to_assembly(self, source):
        """ygo-lang to two-counter assembly; fails on moves that realise no instruction."""
        boot, *lines = parse(source)
        if boot != Line(BOOT):
            raise ProgramError("the controller does not start by clearing position P")
        counter_of = {test: counter for counter, test in TEST.items()}
        plain = {INCREMENT["a"]: ("inc", "a"), INCREMENT["b"]: ("inc", "b"), HALT: ("halt",)}
        assembly, remaining = [], iter(lines)
        for line in remaining:
            match line.words:
                case (test, target) if test in counter_of:
                    counter = counter_of[test]
                    if next(remaining, None) != Line(DECREMENT[counter]):
                        raise ProgramError(f"{test} is not followed by the moves that decrement {counter}")
                    assembly.append(Line(("dec", counter, target), line.label))
                case (word, target) if word == JUMP:
                    assembly.append(Line(("jmp", target), line.label))
                case words if words in plain:
                    assembly.append(Line(plain[words], line.label))
                case words:
                    raise ProgramError(f"no instruction plays {' '.join(words)}")
        return render(self._checked(assembly, COUNTERS), OPERAND_SEPARATOR)

    def lower(self, source):
        """
        Register assembly to two-counter assembly.

        Register number i is the exponent of the i-th prime in counter a,
        and counter b is scratch space that is zero between instructions.
        """
        registers = self.primes(source)
        lines = self._checked(parse(source)[1:], registers)
        names = [line.label or f"_{index}" for index, line in enumerate(lines)]
        lowered = [Line(("inc", "a"))]  # a = 1 holds zero in every register
        for index, line in enumerate(lines):
            name, following = names[index], (names[index + 1 :] or [None])[0]
            match line.words:
                case ("inc", register):
                    lowered += self._multiply(name, registers[register], following)
                case ("dec", register, target):
                    lowered += self._divide(name, registers[register], following, target)
                case words:
                    lowered.append(Line(words, name))
        return render(self._checked(lowered, COUNTERS), OPERAND_SEPARATOR)

    def primes(self, source):
        """The prime of each register a program declares; empty for a two-counter program."""
        lines = parse(source)
        if not lines or lines[0].words[0] != DIRECTIVE:
            return {}
        names = lines[0].words[1:]
        if set(names) & set(COUNTERS) or len(set(names)) < len(names):
            raise ProgramError(f"registers need distinct names other than {' and '.join(COUNTERS)}")
        return dict(zip(names, primes()))

    def load(self, source, values):
        """The program preceded by the instructions that put the given values in its registers."""
        lines = parse(source)
        directive = lines[:1] if self.primes(source) else []
        setup = [Line(("inc", register)) for register, value in values.items() for _ in range(value)]
        return render([*directive, *setup, *lines[len(directive) :]], OPERAND_SEPARATOR)

    def _checked(self, lines, registers):
        labels = {line.label for line in lines}
        for line in lines:
            operation, *operands = line.words
            if ARITY.get(operation) != len(operands):
                raise ProgramError(f"bad instruction: {' '.join(line.words)}")
            if operation in ("inc", "dec") and operands[0] not in registers:
                raise ProgramError(f"unknown register {operands[0]}")
            if operation in ("dec", "jmp") and operands[-1] not in labels:
                raise ProgramError(f"unknown label {operands[-1]}")
        if not lines or lines[-1].words[0] not in ("jmp", "halt"):
            raise ProgramError("a program must end with jmp or halt")
        return lines

    def _multiply(self, name, prime, following):
        """a := prime * a, by moving a into b and back prime-fold."""
        move, back = f"{name}.move", f"{name}.back"
        return [
            Line(("dec", "a", back), name),
            Line(("inc", "b"), move),
            Line(("dec", "a", back)),
            Line(("jmp", move)),
            Line(("dec", "b", following), back),
            *[Line(("inc", "a"))] * prime,
            Line(("jmp", back)),
        ]

    def _divide(self, name, prime, following, target):
        """a := a / prime if prime divides a; otherwise a is rebuilt and control goes to target."""
        group, exact, undo = f"{name}.group", f"{name}.exact", f"{name}.undo"
        remainders = [f"{name}.rest{remainder}" for remainder in range(1, prime)]
        return [
            Line(("dec", "a", exact), name),
            # each pass removes one group of prime units; running out inside a group leaves a remainder
            *[Line(("dec", "a", label), group if label == remainders[0] else None) for label in remainders],
            Line(("inc", "b")),
            Line(("dec", "a", exact)),
            Line(("jmp", group)),
            Line(("dec", "b", following), exact),
            Line(("inc", "a")),
            Line(("jmp", exact)),
            # the remainder labels fall through, so label k puts k units back
            *[Line(("inc", "a"), label) for label in reversed(remainders)],
            Line(("dec", "b", target), undo),
            *[Line(("inc", "a"))] * prime,
            Line(("jmp", undo)),
        ]
