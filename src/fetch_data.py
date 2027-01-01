import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cards

SCRIPTS = ("ProjectIgnis/CardScripts", "8767d36053cf3efcc2d2cbd172772921d84c2ffc")
DATABASE = ("ProjectIgnis/BabelCDB", "f0b61e6aa89e7967e6526dcaf9ac607a0f92f157")
# normal monsters such as Gemini Elf have no script
SCRIPTED_CARDS = [code for code in cards.ALL if code != cards.GEMINI_ELF]
SHARED_SCRIPTS = (
    "archetype_setcode_constants card_counter_constants cards_specific_functions chain constant "
    "debug_utility deprecated_functions proc_equip proc_fusion proc_fusion_spell proc_gemini proc_link "
    "proc_maximum proc_normal proc_pendulum proc_persistent proc_ritual proc_rush proc_skill proc_spirit "
    "proc_synchro proc_union proc_workaround proc_xyz utility"
).split()
DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def download(source, path, target):
    repository, commit = source
    target = DATA_DIR / target
    target.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(f"https://raw.githubusercontent.com/{repository}/{commit}/{path}", target)


def main():
    """Passcodes given as arguments are downloaded in addition to the cards of the paper."""
    scripts = [f"{name}.lua" for name in SHARED_SCRIPTS]
    scripts += [f"official/c{code}.lua" for code in [*SCRIPTED_CARDS, *sys.argv[1:]]]
    jobs = [(DATABASE, "cards.cdb", "cards.cdb")]
    jobs += [(SCRIPTS, name, f"scripts/{name}") for name in scripts]
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda job: download(*job), jobs))
    print(f"saved cards.cdb and {len(scripts)} scripts to {DATA_DIR}")


if __name__ == "__main__":
    main()
