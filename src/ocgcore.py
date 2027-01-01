import ctypes
import struct
import sys
from dataclasses import dataclass, field
from enum import IntEnum

LIBRARY_NAME = {"win32": "ocgcore.dll", "darwin": "libocgcore.dylib"}.get(sys.platform, "libocgcore.so")
# Master Rule 5 zones and trigger rules, with decks kept in the order given
DUEL_FLAGS = 0x800 | 0x2000 | 0x4000 | 0x8000 | 0x20000 | 0x10
MONSTER_ZONES = 7
SPELL_ZONES = 8
EFFECT_INDEX_MASK = 0xFFFFF


class Location(IntEnum):
    DECK = 0x01
    HAND = 0x02
    MZONE = 0x04
    SZONE = 0x08
    GRAVE = 0x10


class Position(IntEnum):
    FACEUP_ATTACK = 0x1
    FACEDOWN_DEFENSE = 0x8


class Status(IntEnum):
    END = 0
    AWAITING = 1
    CONTINUE = 2


class Query(IntEnum):
    CODE = 0x1
    ATTACK = 0x100
    COUNTERS = 0x20000
    END = 0x80000000


class IdleAction(IntEnum):
    SUMMON = 0
    SPECIAL_SUMMON = 1
    SET_SPELL = 4
    ACTIVATE = 5
    TO_BATTLE = 6
    TO_END = 7


class BattleAction(IntEnum):
    ATTACK = 1
    TO_END = 3


class Message(IntEnum):
    RETRY = 1
    WIN = 5
    SELECT_BATTLECMD = 10
    SELECT_IDLECMD = 11
    SELECT_CARD = 15
    SELECT_CHAIN = 16
    SELECT_PLACE = 18
    SELECT_POSITION = 19
    SELECT_TRIBUTE = 20
    SORT_CHAIN = 21
    SORT_CARD = 25
    SELECT_UNSELECT_CARD = 26
    NEW_TURN = 40


# structures of the C API

class CardData(ctypes.Structure):
    _fields_ = [
        ("code", ctypes.c_uint32), ("alias", ctypes.c_uint32), ("setcodes", ctypes.POINTER(ctypes.c_uint16)),
        ("type", ctypes.c_uint32), ("level", ctypes.c_uint32), ("attribute", ctypes.c_uint32),
        ("race", ctypes.c_uint64), ("attack", ctypes.c_int32), ("defense", ctypes.c_int32),
        ("lscale", ctypes.c_uint32), ("rscale", ctypes.c_uint32), ("link_marker", ctypes.c_uint32),
    ]


class Player(ctypes.Structure):
    _fields_ = [
        ("starting_lp", ctypes.c_uint32), ("starting_draw", ctypes.c_uint32), ("draw_per_turn", ctypes.c_uint32),
    ]


CardReader = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(CardData))
CardReaderDone = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.POINTER(CardData))
ScriptReader = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p)
LogHandler = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int)


class DuelOptions(ctypes.Structure):
    _fields_ = [
        ("seed", ctypes.c_uint64 * 4), ("flags", ctypes.c_uint64), ("team1", Player), ("team2", Player),
        ("card_reader", CardReader), ("payload1", ctypes.c_void_p),
        ("script_reader", ScriptReader), ("payload2", ctypes.c_void_p),
        ("log_handler", LogHandler), ("payload3", ctypes.c_void_p),
        ("card_reader_done", CardReaderDone), ("payload4", ctypes.c_void_p),
        ("enable_unsafe_libraries", ctypes.c_uint8),
    ]


class NewCardInfo(ctypes.Structure):
    _fields_ = [
        ("team", ctypes.c_uint8), ("duelist", ctypes.c_uint8), ("code", ctypes.c_uint32),
        ("controller", ctypes.c_uint8), ("location", ctypes.c_uint32), ("sequence", ctypes.c_uint32),
        ("position", ctypes.c_uint32),
    ]


class QueryInfo(ctypes.Structure):
    _fields_ = [
        ("flags", ctypes.c_uint32), ("controller", ctypes.c_uint8), ("location", ctypes.c_uint32),
        ("sequence", ctypes.c_uint32), ("overlay_sequence", ctypes.c_uint32),
    ]


def load_library(path):
    """Load the engine and declare the signatures of the functions used."""
    library = ctypes.CDLL(str(path))
    handle, length = ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)
    signatures = {
        "OCG_CreateDuel": (ctypes.c_int, [ctypes.POINTER(handle), ctypes.POINTER(DuelOptions)]),
        "OCG_DestroyDuel": (None, [handle]),
        "OCG_DuelNewCard": (None, [handle, ctypes.POINTER(NewCardInfo)]),
        "OCG_StartDuel": (None, [handle]),
        "OCG_DuelProcess": (ctypes.c_int, [handle]),
        "OCG_DuelGetMessage": (ctypes.c_void_p, [handle, length]),
        "OCG_DuelSetResponse": (None, [handle, ctypes.c_char_p, ctypes.c_uint32]),
        "OCG_LoadScript": (ctypes.c_int, [handle, ctypes.c_char_p, ctypes.c_uint32, ctypes.c_char_p]),
        "OCG_DuelQueryLocation": (ctypes.c_void_p, [handle, length, ctypes.POINTER(QueryInfo)]),
        "OCG_DuelQueryField": (ctypes.c_void_p, [handle, length]),
    }
    for name, (result, arguments) in signatures.items():
        function = getattr(library, name)
        function.restype, function.argtypes = result, arguments
    return library


# messages sent by the engine

class Reader:
    """Sequential little-endian reader over one message or query result."""

    def __init__(self, data):
        self.data = data
        self.offset = 0

    def read(self, layout):
        """Read the fields of a struct layout; a single field comes back bare."""
        values = struct.unpack_from(f"<{layout}", self.data, self.offset)
        self.offset += struct.calcsize(f"<{layout}")
        return values[0] if len(values) == 1 else values

    def skip(self, size):
        self.offset += size

    def is_done(self):
        return self.offset >= len(self.data)


@dataclass
class Choice:
    """A card offered by a prompt; activations also carry the description of the effect."""

    code: int
    description: int = 0

    @property
    def effect_index(self):
        return self.description & EFFECT_INDEX_MASK


@dataclass
class IdlePrompt:
    """The turn player may act freely in a Main Phase."""

    player: int
    summons: list
    special_summons: list
    spell_sets: list
    activations: list


@dataclass
class BattlePrompt:
    """The turn player may act freely in the Battle Phase."""

    player: int
    activations: list
    attacks: list


@dataclass
class ChainPrompt:
    """A player may respond with one of the listed effects, or must if forced."""

    player: int
    forced: bool
    options: list


@dataclass
class CardPrompt:
    """A player must pick at least `minimum` of the listed cards."""

    player: int
    minimum: int
    options: list


@dataclass
class TributePrompt(CardPrompt):
    """A player must pick monsters to Tribute."""


@dataclass
class UnselectPrompt:
    """A player picks one more of the listed cards, or stops picking."""

    player: int
    options: list


@dataclass
class PlacePrompt:
    """A player must pick a zone; set bits of the mask are unavailable."""

    player: int
    mask: int


@dataclass
class PositionPrompt:
    player: int


@dataclass
class SortPrompt:
    player: int


@dataclass
class Win:
    player: int


@dataclass
class NewTurn:
    player: int


@dataclass
class Retry:
    """The engine rejected the last response."""


@dataclass
class Other:
    """A message that asks for nothing and that the drivers do not use."""

    kind: int


def _choices(reader, layout, description_at=None):
    rows = [reader.read(layout) for _ in range(reader.read("I"))]
    return [Choice(row[0], 0 if description_at is None else row[description_at]) for row in rows]


def _idle(reader):
    player = reader.read("B")
    summons = _choices(reader, "IBBI")
    special_summons = _choices(reader, "IBBI")
    _choices(reader, "IBBB")  # position changes
    _choices(reader, "IBBI")  # monster sets
    spell_sets = _choices(reader, "IBBI")
    activations = _choices(reader, "IBBIQB", description_at=4)
    return IdlePrompt(player, summons, special_summons, spell_sets, activations)


def _battle(reader):
    player = reader.read("B")
    activations = _choices(reader, "IBBIQB", description_at=4)
    return BattlePrompt(player, activations, _choices(reader, "IBBBB"))


def _chain(reader):
    player, _, forced = reader.read("BBB")
    reader.skip(8)  # timing hints
    return ChainPrompt(player, bool(forced), _choices(reader, "IBBIIQB", description_at=5))


def _cards(prompt, layout):
    def decode(reader):
        player, _, minimum, _ = reader.read("BBII")
        return prompt(player, minimum, _choices(reader, layout))
    return decode


def _unselect(reader):
    player, _, _ = reader.read("BBB")
    reader.skip(8)  # minimum and maximum
    return UnselectPrompt(player, _choices(reader, "IBBII"))


def _place(reader):
    player, _, mask = reader.read("BBI")
    return PlacePrompt(player, mask)


DECODERS = {
    Message.RETRY: lambda reader: Retry(),
    Message.WIN: lambda reader: Win(reader.read("B")),
    Message.NEW_TURN: lambda reader: NewTurn(reader.read("B")),
    Message.SELECT_IDLECMD: _idle,
    Message.SELECT_BATTLECMD: _battle,
    Message.SELECT_CHAIN: _chain,
    Message.SELECT_CARD: _cards(CardPrompt, "IBBII"),
    Message.SELECT_TRIBUTE: _cards(TributePrompt, "IBBIB"),
    Message.SELECT_UNSELECT_CARD: _unselect,
    Message.SELECT_PLACE: _place,
    Message.SELECT_POSITION: lambda reader: PositionPrompt(reader.read("B")),
    Message.SORT_CHAIN: lambda reader: SortPrompt(reader.read("B")),
    Message.SORT_CARD: lambda reader: SortPrompt(reader.read("B")),
}


def decode_messages(data):
    """Split the engine's message buffer and decode each message."""
    reader, messages = Reader(data), []
    while not reader.is_done():
        size = reader.read("I")
        body = Reader(data[reader.offset:reader.offset + size])
        reader.skip(size)
        kind = body.read("B")
        messages.append(DECODERS[kind](body) if kind in DECODERS else Other(kind))
    return messages


# responses expected by the engine

def command_response(action, index=0):
    """Answer to an idle or battle prompt: an action and the index of the card it applies to."""
    return struct.pack("<i", (index << 16) | action)


def chain_response(index=None):
    return struct.pack("<i", -1 if index is None else index)


def cards_response(indices):
    return struct.pack(f"<iI{len(indices)}I", 0, len(indices), *indices)


def unselect_response(index=None):
    """Pick the card at an index, or stop picking."""
    return struct.pack("<i", -1) if index is None else struct.pack("<ii", 1, index)


def place_response(player, location, sequence):
    return struct.pack("<BBB", player, location, sequence)


def position_response(position):
    return struct.pack("<i", position)


def sort_response():
    """Keep the order proposed by the engine."""
    return struct.pack("<b", -1)


# query results

@dataclass
class CardState:
    code: int = 0
    attack: int = 0
    counters: dict = field(default_factory=dict)  # counter type -> amount


def decode_cards(data):
    """Decode a location query into one CardState per zone, None for an empty zone."""
    reader, cards = Reader(data), []
    reader.skip(4)  # total size
    while not reader.is_done():
        size = reader.read("H")
        if size == 0:
            cards.append(None)
            continue
        card = CardState()
        while (flag := reader.read("I")) != Query.END:
            if flag == Query.CODE:
                card.code = reader.read("I")
            elif flag == Query.ATTACK:
                card.attack = reader.read("i")
            elif flag == Query.COUNTERS:
                packed = [reader.read("I") for _ in range(reader.read("I"))]
                card.counters = {value & 0xFFFF: value >> 16 for value in packed}
            else:
                reader.skip(size - 4)
            size = reader.read("H")
        cards.append(card)
    return cards


def decode_life_points(data):
    """Life Points of both players from a field query; the engine lets them go below zero."""
    reader, life_points = Reader(data), []
    reader.skip(4)  # duel flags
    for _ in range(2):
        life_points.append(reader.read("i"))
        for _ in range(MONSTER_ZONES + SPELL_ZONES):
            if reader.read("B"):
                reader.skip(5)  # position and overlay count
        reader.skip(24)  # sizes of deck, hand, graveyard, banished, extra deck
    return life_points
