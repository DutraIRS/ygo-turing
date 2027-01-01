# A universal machine within a single turn of Yu-Gi-Oh!

A position of the Yu-Gi-Oh! Trading Card Game from which one player can run any two-counter machine, and so any Turing machine, within one Main Phase. One counter is stored in Spell Counters and the other in Life Points. The player follows a finite list of card moves, sees only whether two of the moves are legal, and wins the duel that turn if and only if the machine halts.

The moves are voluntary, so the result says nothing about optimal play.

## Contents

| Path | What it is |
| --- | --- |
| [paper/neurips.pdf](paper/neurips.pdf), [paper/lipics.pdf](paper/lipics.pdf) | the paper in two layouts, with the proof |
| [paper/explainer.pdf](paper/explainer.pdf) | the same proof for readers who know neither the game nor computability theory |
| [paper/](paper/) | LaTeX sources; both layouts share [paper/sections/](paper/sections/) |
| [programs/](programs/) | example programs in assembly: addition, Collatz, Fibonacci |
| [src/translator.py](src/translator.py) | `Translator`: assembly to card moves and back, and registers to two counters |
| [src/controller.py](src/controller.py) | plays a list of card moves on a duel |
| [src/duel.py](src/duel.py) | the decks and the five moves |
| [src/openings.py](src/openings.py) | two ways to reach the position: on turn 17 with the ten cards, on turn 2 with six more |
| [src/table.py](src/table.py), [src/engine.py](src/engine.py), [src/ocgcore.py](src/ocgcore.py) | binding to the duel engine |
| [src/main.py](src/main.py) | command-line program |

## Run it

Needs Python 3.10 or later and a C++17 compiler (`g++` by default, or set `CXX`). There are no Python dependencies.

```
python src/build_engine.py
python src/fetch_data.py
python src/main.py programs/add.asm a=1 b=2
```

The first command builds [ygopro-core](https://github.com/edo9300/ygopro-core), the engine of the EDOPro simulator, into `data/`. The second downloads the card database and the card scripts of Project Ignis. Both use fixed commits. Nothing downloaded is stored in this repository.

The third command plays the addition program as turn 17 of a duel:

```
loop: a = 1, b = 2 (2 Spell Counters, 8500 LP)
loop: a = 2, b = 1 (4 Spell Counters, 4500 LP)
loop: a = 3, b = 0 (6 Spell Counters, 500 LP)
done: a = 3, b = 0 (6 Spell Counters, 500 LP)
halted: Magical Marionette attacks for 9200, player 1 wins the duel on turn 17 after 230 card activations
player 2 was offered 0 choices during the turn
```

Options:

- `--cards` prints every card as it is played, with the Life Points and Spell Counters after it.
- `--moves` prints the list of card moves (ygo-lang) and stops.
- `--watch LABEL` reports only at that label. It can be given more than once.
- `--turn2` reaches the same position on turn 2, with six more cards in the deck (appendix C of the paper).

More examples:

```
python src/main.py programs/collatz.asm a=6 --watch halt
python src/main.py programs/fibonacci.asm n=2 --watch loop --watch done
```

The engine gets slower as a turn gets longer. Fibonacci with `n=2` needs 11,446 card activations and takes a few minutes. `n=3` needs 114,866 and takes about two and a half hours.

## The two languages

Assembly has four instructions. A program without a `registers` line uses the two counters `a` and `b` of the duel.

```
loop:   dec b, done     ; if b is zero go to done, otherwise b := b - 1
        inc a           ; a := a + 1
        jmp loop
done:   halt
```

ygo-lang is a list of card moves. `G`, `E`, `X`, `R` and `A` are the moves of the paper, `E? l` and `R? l` jump to `l` if that move is illegal, and `goto l` jumps.

```
            G G E E X E E X E E X E E X E E X R R R R R
loop:       E? done
            E E X E E X R
            G G G G E E X E E X
            goto loop
done:       G G E E X  (30 times)  A
```

A program that starts with `registers x y t n` may use those names. It is compiled to the two counters by keeping `a = 2^x * 3^y * 5^t * 7^n`.

```python
from translator import Translator

translator = Translator()
moves = translator.to_moves(assembly)        # two-counter assembly to ygo-lang
assembly = translator.to_assembly(moves)     # and back
counters = translator.lower(register_code)   # registers to two-counter assembly
```

## Building the paper

```
cd paper
latexmk -xelatex neurips.tex
latexmk -xelatex lipics.tex
latexmk -xelatex explainer.tex
```

`pdflatex` works as well. The card images in the first figure belong to Konami and are not stored here. `python src/fetch_art.py` downloads them to `paper/art/`. Without them the figure shows empty frames, as it does with `\cardartfalse` in [paper/sections/macros.tex](paper/sections/macros.tex).

## Licence

The code and the text are released into the public domain under the [Unlicense](LICENSE). This does not cover the files in [paper/styles/](paper/styles/), which belong to their authors (the LIPIcs class is under the LaTeX Project Public License), nor the card images.
