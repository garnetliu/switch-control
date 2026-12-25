"""Damage：一只宝可梦打另一只，一回合打掉多少血。"""

from collections.abc import Mapping
from dataclasses import replace
from typing import ClassVar

from ...types import Move, Pokemon


class Damage:
    """attacker 打 defender 的伤害，公式照上游 AutoMaxLair 的 matchup_scoring.py，没有天气和场地时的算法。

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

    def __init__(self, attacker: Pokemon, defender: Pokemon):
        self._attacker = attacker
        self._defender = defender

    def move(self, index: int) -> float:
        """用第 index 个招式的伤害；attacker 正在极巨化时用对应的极巨招式。"""
        attacker, defender = self._attacker, self._defender
        regular_move = attacker.moves[index]
        move = attacker.max_moves[index] if attacker.dynamax else regular_move
        move_type = move.type_id
        # 随机数在 0.85 到 1 之间，取平均
        factor = 0.925 * move.accuracy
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
            move, regular_move.type_id if attacker.dynamax else move_type
        )
        for aura, aura_type in (("fairy-aura", "fairy"), ("dark-aura", "dark")):
            if move_type == aura_type and aura in (attacker.ability, defender.ability):
                factor *= 1.33
        attack, defense = self._attack_and_defense(move)
        base = (2 / 5 * attacker.level + 2) * move.power * attack / defense / 50 + 2
        return base * factor / defender.stats[0]

    def average(self) -> float:
        """每个招式的伤害的平均。"""
        count = len(self._attacker.moves)
        return sum(self.move(index) for index in range(count)) / count

    def teammate(self) -> float:
        """attacker 是电脑队友时，平均一回合的伤害，按没极巨化、实测的出招比例算。给对方回血的招式按 0 算。"""
        regular = Damage(replace(self._attacker, dynamax=False), self._defender)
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

    def _attack_and_defense(self, move: Move) -> tuple[int, int]:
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
        return special_attack, defender_special_defense
