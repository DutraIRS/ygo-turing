from ocgcore import (
    BattleAction, BattlePrompt, CardPrompt, ChainPrompt, IdleAction, IdlePrompt, Location, NewTurn,
    PlacePrompt, Position, PositionPrompt, Retry, SortPrompt, Status, TributePrompt, UnselectPrompt, Win,
    cards_response, chain_response, command_response, place_response, position_response, sort_response,
    unselect_response,
)

FIRST_PLAYER = 0
# location, bit offset in a zone mask and order of use of the five main zones of each kind;
# the outer Spell & Trap Zones double as Pendulum Zones, so they are used last
ZONES = ((Location.MZONE, 0, (0, 1, 2, 3, 4)), (Location.SZONE, 8, (1, 2, 3, 0, 4)))


class IllegalMove(Exception):
    """The rules, as the engine applies them, do not allow the move."""


class Table:
    """A duel seen by one of its players; the other one only passes."""

    def __init__(self, engine, handle, player=FIRST_PLAYER):
        self.engine = engine
        self.handle = handle
        self.player = player
        self.pending = None  # the free decision the player faces
        self.winner = None
        self.turn = 0
        self.opponent_choices = 0

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.engine.destroy_duel(self.handle)

    def start(self):
        self.engine.start(self.handle)
        self._advance()

    # state inspection

    def life_points(self, player=None):
        return self.engine.life_points(self.handle)[self._seat(player)]

    def cards_in(self, location, player=None):
        return [card for card in self.engine.cards_in(self.handle, self._seat(player), location) if card]

    def codes_in(self, location, player=None):
        return sorted(card.code for card in self.cards_in(location, player))

    def card(self, code, location):
        """State of the player's copy of a card in a location."""
        return next(card for card in self.cards_in(location) if card.code == code)

    # free decisions of the player

    def can_activate(self, code, effect=None):
        return self._offered("activations", code, effect) is not None

    def activate(self, code, effect=None):
        self._command(IdleAction.ACTIVATE, "activations", code, effect)

    def summon(self, code):
        self._command(IdleAction.SUMMON, "summons", code)

    def special_summon(self, code):
        self._command(IdleAction.SPECIAL_SUMMON, "special_summons", code)

    def set_spell(self, code):
        self._command(IdleAction.SET_SPELL, "spell_sets", code)

    def end_turn(self):
        self._respond(command_response(IdleAction.TO_END))

    def attack(self, code):
        self._respond(command_response(IdleAction.TO_BATTLE))
        self._command(BattleAction.ATTACK, "attacks", code)

    def choose_cards(self, prompt):
        """Indices of the cards the player picks when an effect asks for some."""
        raise NotImplementedError

    def choose_card(self, prompt):
        """Index of the next card when cards are picked one at a time, None to stop picking."""
        raise NotImplementedError

    # engine plumbing

    def _seat(self, player):
        return self.player if player is None else player

    def _offered(self, kind, code, effect=None):
        """Index of a card among the options of the pending decision, None if it is not offered."""
        options = getattr(self.pending, kind, []) if self.pending else []
        matches = (
            index for index, option in enumerate(options)
            if option.code == code and effect in (None, option.effect_index)
        )
        return next(matches, None)

    def _command(self, action, kind, code, effect=None):
        index = self._offered(kind, code, effect)
        if index is None:
            raise IllegalMove(f"card {code} is not among the {kind} on offer")
        self._respond(command_response(action, index))

    def _respond(self, response):
        self.pending = None
        self.engine.respond(self.handle, response)
        self._advance()

    def _advance(self):
        """Run the engine until the player has a free decision or the duel is over."""
        while True:
            status, messages = self.engine.process(self.handle)
            for message in messages:
                match message:
                    case NewTurn():
                        self.turn += 1
                    case Win(player=player):
                        self.winner = player
                    case Retry():
                        raise IllegalMove("the engine rejected the response")
            if self.winner is not None or status == Status.END:
                return
            if status == Status.CONTINUE:
                continue
            request = messages[-1]
            # the engine also opens response windows with nothing to respond with
            is_empty_window = isinstance(request, ChainPrompt) and not request.options
            if request.player != self.player and not is_empty_window:
                self.opponent_choices += 1
            if isinstance(request, (IdlePrompt, BattlePrompt)) and request.player == self.player:
                self.pending = request
                return
            self.engine.respond(self.handle, self._forced_answer(request))

    def _forced_answer(self, request):
        """Fixed answers to every prompt that follows from a move already chosen."""
        match request:
            case IdlePrompt():
                return command_response(IdleAction.TO_END)
            case BattlePrompt():
                return command_response(BattleAction.TO_END)
            case ChainPrompt(forced=forced):
                return chain_response(0 if forced else None)
            case PlacePrompt(player=player, mask=mask):
                return place_response(player, *self._free_zone(mask))
            case PositionPrompt():
                return position_response(Position.FACEUP_ATTACK)
            case TributePrompt():
                return cards_response([0])
            case CardPrompt(player=player, minimum=minimum) if player != self.player:
                return cards_response(list(range(minimum)))
            case CardPrompt():
                return cards_response(self.choose_cards(request))
            case UnselectPrompt():
                return unselect_response(self.choose_card(request))
            case SortPrompt():
                return sort_response()
        raise NotImplementedError(f"unexpected prompt {request}")

    @staticmethod
    def _free_zone(mask):
        for location, offset, order in ZONES:
            for sequence in order:
                if not mask & (1 << (offset + sequence)):
                    return location, sequence
        raise IllegalMove("no free zone")
