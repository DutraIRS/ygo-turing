import ctypes
import re
import sqlite3
from pathlib import Path

import ocgcore
from ocgcore import Position, Status

# requested by the engine but not needed: its dummy card and the fan-made card helpers
ABSENT_SCRIPTS = {"c0.lua", "proc_unofficial.lua"}
STARTUP_SCRIPTS = ("constant.lua", "utility.lua")
TYPE_NORMAL_MONSTER = 0x11
COPY_LIMIT = 3
LOG_ERROR = 0
NO_SETCODES = (ctypes.c_uint16 * 1)(0)
# the database packs the Pendulum Scales into the level column
CARD_COLUMNS = {
    "alias": "alias", "type": "type", "level": "level & 255", "attribute": "attribute", "race": "race",
    "attack": "atk", "defense": "def", "lscale": "(level >> 24) & 255", "rscale": "(level >> 16) & 255",
}


class EngineError(Exception):
    """The engine or one of its scripts reported an error."""


class Engine:
    def __init__(self, data_dir):
        data_dir = Path(data_dir)
        self.library = ocgcore.load_library(data_dir / ocgcore.LIBRARY_NAME)
        self.database = sqlite3.connect(f"file:{data_dir / 'cards.cdb'}?mode=ro", uri=True)
        self.script_dir = data_dir / "scripts"
        self.errors = []
        # ctypes callbacks must stay referenced for as long as the engine may call them
        self.callbacks = (
            ocgcore.CardReader(self._read_card),
            ocgcore.ScriptReader(self._read_script),
            ocgcore.LogHandler(self._log),
        )

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.database.close()

    def create_duel(self, starting_lp=8000, starting_draw=5, draw_per_turn=1):
        """Create a duel with fixed deck orders; both players get the same settings."""
        team = ocgcore.Player(starting_lp, starting_draw, draw_per_turn)
        card_reader, script_reader, log_handler = self.callbacks
        options = ocgcore.DuelOptions(
            seed=(1, 2, 3, 4), flags=ocgcore.DUEL_FLAGS, team1=team, team2=team,
            card_reader=card_reader, script_reader=script_reader, log_handler=log_handler,
        )
        handle = ctypes.c_void_p()
        if self.library.OCG_CreateDuel(ctypes.byref(handle), ctypes.byref(options)):
            raise EngineError("duel creation failed")
        for name in STARTUP_SCRIPTS:
            self._load_script(handle, name)
        self._raise_errors()
        return handle

    def destroy_duel(self, handle):
        self.library.OCG_DestroyDuel(handle)

    def add_card(self, handle, player, code, location, sequence=0, position=Position.FACEDOWN_DEFENSE):
        """Put a card into a duel that has not started yet."""
        info = ocgcore.NewCardInfo(
            team=player, duelist=0, code=code, controller=player,
            location=location, sequence=sequence, position=position,
        )
        self.library.OCG_DuelNewCard(handle, ctypes.byref(info))

    def start(self, handle):
        self.library.OCG_StartDuel(handle)

    def process(self, handle):
        """Advance the duel; returns its status and the messages produced."""
        status = Status(self.library.OCG_DuelProcess(handle))
        self._raise_errors()
        length = ctypes.c_uint32()
        buffer = self.library.OCG_DuelGetMessage(handle, ctypes.byref(length))
        return status, ocgcore.decode_messages(ctypes.string_at(buffer, length.value))

    def respond(self, handle, response):
        self.library.OCG_DuelSetResponse(handle, response, len(response))

    def cards_in(self, handle, player, location):
        """State of the cards of one player in one location, None for an empty zone."""
        info = ocgcore.QueryInfo(
            flags=ocgcore.Query.CODE | ocgcore.Query.ATTACK | ocgcore.Query.COUNTERS,
            controller=player, location=location,
        )
        length = ctypes.c_uint32()
        buffer = self.library.OCG_DuelQueryLocation(handle, ctypes.byref(length), ctypes.byref(info))
        return ocgcore.decode_cards(ctypes.string_at(buffer, length.value))

    def life_points(self, handle):
        length = ctypes.c_uint32()
        buffer = self.library.OCG_DuelQueryField(handle, ctypes.byref(length))
        return ocgcore.decode_life_points(ctypes.string_at(buffer, length.value))

    def vanilla_monsters(self, count, excluded=0):
        """Codes of TCG monsters without effects, at most three copies each."""
        rows = self.database.execute(
            "select id from datas where type = ? and alias = 0 and ot = 3 and level <= 4 and id <> ? "
            "order by id limit ?",
            (TYPE_NORMAL_MONSTER, excluded, -(-count // COPY_LIMIT)),
        )
        return [code for (code,) in rows for _ in range(COPY_LIMIT)][:count]

    def _card_row(self, code):
        row = self.database.execute(
            f"select {', '.join(CARD_COLUMNS.values())} from datas where id = ?", (code,)
        ).fetchone()
        if row is None:
            raise EngineError(f"card {code} missing from database")
        return dict(zip(CARD_COLUMNS, row))

    def _read_card(self, _payload, code, data):
        try:
            row = self._card_row(code)
            card = data.contents
            card.code, card.setcodes = code, NO_SETCODES
            for name, value in row.items():
                setattr(card, name, value)
        except Exception as error:  # an exception cannot cross the C boundary
            self.errors.append(str(error))

    def _read_script(self, _payload, handle, name):
        try:
            return self._load_script(handle, name.decode())
        except Exception as error:  # an exception cannot cross the C boundary
            self.errors.append(str(error))
            return 0

    def _load_script(self, handle, name):
        source = self._script_source(name).encode()
        return self.library.OCG_LoadScript(handle, source, len(source), name.encode())

    def _script_source(self, name):
        if name in ABSENT_SCRIPTS:
            return ""
        card = re.fullmatch(r"c(\d+)\.lua", name)
        if not card:
            return (self.script_dir / name).read_text(encoding="utf-8")
        # monsters without effects have no script
        if self._card_row(int(card[1]))["type"] == TYPE_NORMAL_MONSTER:
            return ""
        return (self.script_dir / "official" / name).read_text(encoding="utf-8")

    def _log(self, _payload, text, kind):
        if kind == LOG_ERROR:
            self.errors.append(text.decode(errors="replace"))

    def _raise_errors(self):
        if self.errors:
            errors, self.errors = self.errors, []
            raise EngineError("; ".join(errors))
