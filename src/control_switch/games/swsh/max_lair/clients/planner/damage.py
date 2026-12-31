"""Damage：一只宝可梦打另一只，一回合打掉多少血。"""

from collections.abc import Mapping
from dataclasses import replace
from typing import ClassVar

from ...types import Field, Move, Pokemon, Terrain, Weather


class Damage:
    """attacker 打 defender 的伤害，公式照上游 AutoMaxLair 的 matchup_scoring.py。

    伤害都以对方不极巨化时的最大血量为 1，取随机数的平均，不算会心一击。
    """

    _TYPES = (
        "normal",
        "fire",
        "water",
        "electric",
        "grass",
        "ice",
        "fighting",
        "poison",
        "ground",
        "flying",
        "psychic",
        "bug",
        "rock",
        "ghost",
        "dragon",
        "dark",
        "steel",
        "fairy",
    )
    # 属性相克表：_TYPE_CHART[招式属性][防守方属性] 是伤害倍率，顺序同 _TYPES
    _TYPE_CHART = (
        (1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0.5, 0, 1, 1, 0.5, 1),
        (1, 0.5, 0.5, 1, 2, 2, 1, 1, 1, 1, 1, 2, 0.5, 1, 0.5, 1, 2, 1),
        (1, 2, 0.5, 1, 0.5, 1, 1, 1, 2, 1, 1, 1, 2, 1, 0.5, 1, 1, 1),
        (1, 1, 2, 0.5, 0.5, 1, 1, 1, 0, 2, 1, 1, 1, 1, 0.5, 1, 1, 1),
        (1, 0.5, 2, 1, 0.5, 1, 1, 0.5, 2, 0.5, 1, 0.5, 2, 1, 0.5, 1, 0.5, 1),
        (1, 0.5, 0.5, 1, 2, 0.5, 1, 1, 2, 2, 1, 1, 1, 1, 2, 1, 0.5, 1),
        (2, 1, 1, 1, 1, 2, 1, 0.5, 1, 0.5, 0.5, 0.5, 2, 0, 1, 2, 2, 0.5),
        (1, 1, 1, 1, 2, 1, 1, 0.5, 0.5, 1, 1, 1, 0.5, 0.5, 1, 1, 0, 2),
        (1, 2, 1, 2, 0.5, 1, 1, 2, 1, 0, 1, 0.5, 2, 1, 1, 1, 2, 1),
        (1, 1, 1, 0.5, 2, 1, 2, 1, 1, 1, 1, 2, 0.5, 1, 1, 1, 0.5, 1),
        (1, 1, 1, 1, 1, 1, 2, 2, 1, 1, 0.5, 1, 1, 1, 1, 0, 0.5, 1),
        (1, 0.5, 1, 1, 2, 1, 0.5, 0.5, 1, 0.5, 2, 1, 1, 0.5, 1, 2, 0.5, 0.5),
        (1, 2, 1, 1, 1, 2, 0.5, 1, 0.5, 2, 1, 2, 1, 1, 1, 1, 0.5, 1),
        (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2, 1, 1, 2, 1, 0.5, 1, 1),
        (1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2, 1, 0.5, 0),
        (1, 1, 1, 1, 1, 1, 0.5, 1, 1, 1, 2, 1, 1, 2, 1, 0.5, 1, 0.5),
        (1, 0.5, 0.5, 0.5, 1, 2, 1, 1, 1, 1, 1, 1, 2, 1, 1, 1, 0.5, 2),
        (1, 0.5, 1, 1, 1, 1, 2, 0.5, 1, 1, 1, 1, 1, 1, 2, 2, 0.5, 1),
    )
    # 极巨化之后血量是原来的几倍，实测的
    _DYNAMAX_HP = 1.9
    # 对手打自己和打队友的机会
    _HIT_SELF, _HIT_TEAMMATES = 0.25, 0.75
    # 这些特性把一般属性的招式变成别的属性，伤害 1.2 倍
    _SKINS: ClassVar[Mapping[str, str]] = {
        "refrigerate": "ice",
        "aerilate": "flying",
        "galvanize": "electric",
        "pixilate": "fairy",
    }
    # 这些特性不受对方的特性影响
    _IGNORES_ABILITY = ("mold-breaker", "turboblaze", "teravolt")
    # 对方是这个特性时，这种属性的招式的倍率；-1 是反而给对方回血
    _ABILITY_FACTORS: ClassVar[Mapping[tuple[str, str], float]] = {
        ("ground", "levitate"): 0.0,
        ("water", "water-absorb"): -1.0,
        ("water", "storm-drain"): -1.0,
        ("water", "dry-skin"): -1.0,
        ("fire", "flash-fire"): -1.0,
        ("fire", "fluffy"): 2.0,
        ("fire", "dry-skin"): 2.0,
        ("fire", "thick-fat"): 0.5,
        ("fire", "heatproof"): 0.5,
        ("grass", "sap-sipper"): -1.0,
        ("electric", "lightning-rod"): -1.0,
        ("electric", "motor-drive"): -1.0,
        ("electric", "volt-absorb"): -1.0,
        ("ice", "thick-fat"): 0.5,
    }
    # 铁拳加强的拳头招式、强壮之颚加强的咬招式
    _PUNCHES = (
        "bullet-punch",
        "comet-punch",
        "dizzy-punch",
        "double-iron-bash",
        "drain-punch",
        "dynamic-punch",
        "fire-punch",
        "focus-punch",
        "hammer-arm",
        "ice-hammer",
        "ice-punch",
        "mach-punch",
        "mega-punch",
        "meteor-mash",
        "plasma-fists",
        "power-up-punch",
        "shadow-punch",
        "sky-uppercut",
        "surging-strikes",
        "thunder-punch",
        "wicked-blow",
    )
    _BITES = (
        "bite",
        "crunch",
        "fire-fang",
        "fishious-rend",
        "hyper-fang",
        "ice-fang",
        "jaw-lock",
        "poison-fang",
        "psychic-fangs",
        "thunder-fang",
    )
    # 电脑队友出招的比例，实测的（docs/实测-队友出招和对手出手.md）：
    # 带几个变化招式时出变化招式的比例；出进攻招式时，按伤害从高到低各出多少
    _STATUS_SHARES: ClassVar[Mapping[int, float]] = {0: 0.0, 1: 0.312, 2: 0.552, 3: 0.812, 4: 1.0}
    _ATTACK_SHARES: ClassVar[Mapping[int, tuple[float, ...]]] = {
        1: (1.0,),
        2: (0.814, 0.186),
        3: (0.768, 0.160, 0.073),
        4: (0.682, 0.147, 0.118, 0.053),
    }

    # 天气把天气球变成什么属性
    _WEATHER_TYPES: ClassVar[Mapping[Weather, str]] = {
        "sunlight": "fire",
        "rain": "water",
        "hail": "ice",
        "sandstorm": "rock",
    }
    # 这种天气里，这种属性的招式的倍率
    _WEATHER_FACTORS: ClassVar[Mapping[tuple[Weather, str], float]] = {
        ("sunlight", "fire"): 1.5,
        ("sunlight", "water"): 0.5,
        ("rain", "water"): 1.5,
        ("rain", "fire"): 0.5,
    }
    # 这种天气里，单独一个招式的倍率：日光束不用蓄力或者威力减半，打雷、暴风、暴风雪的命中率（平时 0.7）变了
    _WEATHER_MOVES: ClassVar[Mapping[tuple[Weather, str], float]] = {
        ("sunlight", "solar-beam"): 2.0,
        ("rain", "solar-beam"): 0.5,
        ("hail", "solar-beam"): 0.5,
        ("sandstorm", "solar-beam"): 0.5,
        ("sunlight", "thunder"): 0.5 / 0.7,
        ("sunlight", "hurricane"): 0.5 / 0.7,
        ("rain", "thunder"): 1.0 / 0.7,
        ("rain", "hurricane"): 1.0 / 0.7,
        ("hail", "blizzard"): 1.0 / 0.7,
    }
    # 青草场地里打在地面上的宝可梦，威力减半的招式
    _GRASSY_HALVED = ("earthquake", "bulldoze")
    # 比别的招式先出的进攻招式，精神场地里打不到在地面上的宝可梦。
    # 青草滑梯只在青草场地里先出，不算；疾风之翼的飞行招式要满血才先出，不知道还剩多少血，也不算
    _PRIORITY_MOVES = (
        "accelerock",
        "aqua-jet",
        "bullet-punch",
        "extreme-speed",
        "first-impression",
        "ice-shard",
        "quick-attack",
        "shadow-sneak",
        "sucker-punch",
        "vacuum-wave",
    )
    # 场地把大地波动变成什么属性；除了薄雾场地，这种属性的招式还会加强
    _TERRAIN_TYPES: ClassVar[Mapping[Terrain, str]] = {
        "electric": "electric",
        "grassy": "grass",
        "psychic": "psychic",
        "misty": "fairy",
    }
    # 范围招式同时打几个目标时的倍率
    _SPREAD_FACTOR = 0.75
    # 没有天气和场地
    _CLEAR = Field()

    def __init__(self, attacker: Pokemon, defender: Pokemon, field: Field = _CLEAR):
        self._attacker = attacker
        self._defender = defender
        self._field = field

    def move(self, index: int, *, many_targets: bool = False) -> float:
        """用第 index 个招式的伤害；attacker 正在极巨化时用对应的极巨招式。

        many_targets 是对面有几个目标，范围招式会减弱。
        """
        attacker, defender = self._attacker, self._defender
        regular_move = attacker.moves[index]
        move = attacker.max_moves[index] if attacker.dynamax else regular_move
        # 随机数在 0.85 到 1 之间，取平均
        factor = 0.925 * move.accuracy
        if many_targets and move.is_spread:
            factor *= self._SPREAD_FACTOR
        # 天气、场地会改招式的属性，要在算特性、属性相克之前
        move_type = self._field_type(regular_move, move.type_id)
        factor *= self._weather_factor(move, move_type) * self._terrain_factor(move, move_type)
        if move_type == "normal" and attacker.ability in self._SKINS:
            move_type = self._SKINS[attacker.ability]
            factor *= 1.2
        elif move_type != "normal" and attacker.ability == "normalize":
            move_type = "normal"
            factor *= 1.2
        if move_type in attacker.type_ids:
            factor *= 1.5
        if move.name_id != "thousand-arrows" or "flying" not in defender.type_ids:
            factor *= self._type_factor(move_type)
        # 上游判断特性时，极巨化了也用普通招式的属性
        factor *= self._ability_factor(
            move,
            self._field_type(regular_move, regular_move.type_id) if attacker.dynamax else move_type,
        )
        for aura, aura_type in (("fairy-aura", "fairy"), ("dark-aura", "dark")):
            if move_type == aura_type and aura in (attacker.ability, defender.ability):
                factor *= 1.33
        attack, defense = self._attack_and_defense(move)
        base = (2 / 5 * attacker.level + 2) * self._power(move) * attack / defense / 50 + 2
        return base * factor / defender.stats[0]

    def average(self, *, many_targets: bool = False) -> float:
        """每个招式的伤害的平均。"""
        count = len(self._attacker.moves)
        return sum(self.move(index, many_targets=many_targets) for index in range(count)) / count

    def max_average(self) -> float:
        """attacker 正在极巨化时，前 4 个极巨招式的伤害的平均。"""
        count = min(4, len(self._attacker.max_moves))
        return sum(self.move(index) for index in range(count)) / count

    def hit_one(self, to_self: float, to_teammates: float) -> float:
        """attacker 是对手、defender 是自己，对手只打一个目标时的伤害，按打自己、打队友的机会平均。

        自己极巨化之后血量多了，打自己的伤害按比例减少。
        """
        hp = self._DYNAMAX_HP if self._defender.dynamax else 1.0
        return self._HIT_SELF * to_self / hp + self._HIT_TEAMMATES * to_teammates

    def teammate(self) -> float:
        """attacker 是电脑队友时，平均一回合的伤害，按没极巨化、实测的出招比例算。给对方回血的招式按 0 算。"""
        regular = Damage(replace(self._attacker, dynamax=False), self._defender, self._field)
        moves = self._attacker.moves
        attacks = sorted(
            (
                max(regular.move(index), 0.0)
                for index, move in enumerate(moves)
                if move.base_power > 0
            ),
            reverse=True,
        )
        if not attacks:
            return 0.0
        status = self._STATUS_SHARES[len(moves) - len(attacks)]
        shares = self._ATTACK_SHARES[len(attacks)]
        return (1 - status) * sum(
            share * value for share, value in zip(shares, attacks, strict=True)
        )

    def _field_type(self, regular_move: Move, move_type: str) -> str:
        """天气球、大地波动的属性跟着天气、场地变，极巨化之后也变；别的招式还是 move_type。

        regular_move 是没极巨化时的招式。
        """
        weather, terrain = self._field.weather, self._field.terrain
        if regular_move.name_id == "weather-ball" and weather is not None:
            return self._WEATHER_TYPES[weather]
        if (
            regular_move.name_id == "terrain-pulse"
            and terrain is not None
            and self._grounded(self._attacker)
        ):
            return self._TERRAIN_TYPES[terrain]
        return move_type

    def _power(self, move: Move) -> float:
        """招式的威力。铁滚轮只有在有场地时用得出来，数据里按用不出来写成了 0。"""
        if move.name_id == "steel-roller" and self._field.terrain is not None:
            return move.base_power
        return move.power

    def _weather_factor(self, move: Move, move_type: str) -> float:
        """天气的倍率。move_type 是天气、场地改变之后的属性。"""
        weather = self._field.weather
        if weather is None:
            return 1.0
        factor = self._WEATHER_MOVES.get((weather, move.name_id), 1.0)
        if move.name_id == "weather-ball":
            factor *= 2
        return factor * self._WEATHER_FACTORS.get((weather, move_type), 1.0)

    def _terrain_factor(self, move: Move, move_type: str) -> float:
        """场地的倍率：出招的在地面上才有的，和挨打的在地面上才有的。move_type 是天气、场地改变之后的属性。"""
        terrain = self._field.terrain
        if terrain is None:
            return 1.0
        factor = 1.0
        if self._grounded(self._attacker):
            factor *= self._grounded_attacker_factor(terrain, move, move_type)
        if self._grounded(self._defender):
            factor *= self._grounded_defender_factor(terrain, move, move_type)
        return factor

    def _grounded_attacker_factor(self, terrain: Terrain, move: Move, move_type: str) -> float:
        """出招的在地面上时，场地的倍率。"""
        factor = 1.0
        if move.name_id == "terrain-pulse":
            factor *= 2
        elif terrain == "psychic" and move.name_id == "expanding-force":
            factor *= 1.5
        if terrain != "misty" and move_type == self._TERRAIN_TYPES[terrain]:
            factor *= 1.3
        return factor

    def _grounded_defender_factor(self, terrain: Terrain, move: Move, move_type: str) -> float:
        """挨打的在地面上时，场地的倍率。"""
        if terrain == "electric" and move.name_id == "rising-voltage":
            return 2.0
        if terrain == "grassy" and move.name_id in self._GRASSY_HALVED:
            return 0.5
        if terrain == "misty" and move_type == "dragon":
            return 0.5
        if terrain == "psychic" and move.name_id in self._PRIORITY_MOVES:
            return 0.0
        return 1.0

    @staticmethod
    def _grounded(pokemon: Pokemon) -> bool:
        """在不在地面上：飞行属性或者特性是飘浮的，有一个就不在。"""
        return "flying" not in pokemon.type_ids and pokemon.ability != "levitate"

    def _type_factor(self, move_type: str) -> float:
        """属性相克的倍率，对方有两个属性时乘起来。"""
        factor = 1.0
        for defender_type in self._defender.type_ids:
            factor *= self._TYPE_CHART[self._TYPES.index(move_type)][
                self._TYPES.index(defender_type)
            ]
        return factor

    def _ability_factor(self, move: Move, move_type: str) -> float:
        """双方特性的倍率。"""
        ability = self._attacker.ability
        factor = 1.0
        if ability not in self._IGNORES_ABILITY and move.name_id != "thousand-arrows":
            factor = self._ABILITY_FACTORS.get((move_type, self._defender.ability), 1.0)
        if ability == "iron-fist" and move.name_id in self._PUNCHES:
            factor *= 1.2
        elif ability == "strong-jaw" and move.name_id in self._BITES:
            factor *= 1.5
        return factor

    def _attack_and_defense(self, move: Move) -> tuple[int, float]:
        """这个招式用双方的哪两项能力。"""
        _, attack, defense, special_attack, _, _ = self._attacker.stats
        _, defender_attack, defender_defense, _, defender_special_defense, _ = self._defender.stats
        if move.category == "physical":
            if move.name_id == "body-press":
                attack = defense
            elif move.name_id == "foul-play":
                attack = defender_attack
            return attack, defender_defense
        if move.name_id in ("psystrike", "psyshock"):
            return special_attack, defender_defense
        # 沙暴里岩石属性的特防是 1.5 倍
        if self._field.weather == "sandstorm" and "rock" in self._defender.type_ids:
            return special_attack, defender_special_defense * 1.5
        return special_attack, defender_special_defense
