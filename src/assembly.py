import re
from dataclasses import dataclass

COMMENT = ";"
LABEL = re.compile(r"[\w.]+")
LABEL_WIDTH = 12


class ProgramError(ValueError):
    pass


@dataclass(frozen=True)
class Line:
    """One instruction of assembly or of ygo-lang, with the label that names it."""

    words: tuple
    label: str | None = None


def parse(source):
    """Lines of a program; a label on a line of its own names the next instruction."""
    lines, pending = [], None
    for number, raw in enumerate(source.splitlines(), start=1):
        label, colon, body = raw.split(COMMENT, 1)[0].rpartition(":")
        label = label.strip()
        if colon and not LABEL.fullmatch(label):
            raise ProgramError(f"line {number}: bad label {label!r}")
        if label and pending:
            raise ProgramError(f"line {number}: {pending} and {label} name the same instruction")
        pending = label or pending
        words = tuple(re.split(r"[\s,]+", body.strip())) if body.strip() else ()
        if words:
            lines.append(Line(words, pending))
            pending = None
    if pending:
        raise ProgramError(f"label {pending} names no instruction")
    return lines


def render(lines, separator=" "):
    """Text of a program; the separator goes between the operands of an instruction."""
    rows = []
    for line in lines:
        label = f"{line.label}:" if line.label else ""
        head, *operands = line.words
        rows.append(f"{label:<{LABEL_WIDTH}}{head} {separator.join(operands)}".rstrip())
    return "\n".join(rows) + "\n"
