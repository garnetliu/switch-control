"""剑盾共用的类型：宝可梦、招式、场地天气。"""

import logging
import math
from dataclasses import dataclass, field
from typing import ClassVar


@dataclass(frozen=True)
class Move:
    id_num: int
    name_id: str
    names: dict[str, str]
    type_id: str
    category: str
    base_power: float
    accuracy: float
    pp: int
    effect: str
    probability: float | None
    is_spread: bool
    correction_factor: float

    @property
    def power(self) -> float:
        """修正后的威力。"""
        return self.base_power * self.correction_factor

    def name(self, language: str) -> str:
        """招式名，没有这种语言的名字就返回 name_id。"""
        return self.names.get(language, self.name_id)


@dataclass
class Pokemon:
    id_num: int
    name_id: str
    names: dict[str, str]
    ability_name_id: str
    abilities: dict[str, str]
    type_ids: list[str]
    types: list[dict[str, str]]
    base_stats: tuple[int, ...]
    moves: tuple[Move, ...]
    max_moves: tuple[Move, ...]
    level: int
    ivs: tuple[int, ...]
    evs: tuple[int, ...]
    nature: tuple[float, ...]
    # 剩余血量，0 到 1
    hp: float = 1.0
    # 每个招式剩余的 PP，顺序和 moves 一致；不传就是满的
    pp: list[int] = field(default_factory=list)
    # 正在极巨化
    dynamax: bool = False
    # 异常状态，例如 "burn"；没有就是 None
    status: str | None = None

    def __post_init__(self) -> None:
        # 复制宝可梦（dataclasses.replace）时也复制一份 PP，扣 PP 不会改到共用的数据
        self.pp = list(self.pp) if self.pp else [move.pp for move in self.moves]

    @property
    def stats(self) -> tuple[float, ...]:
        """能力值：HP、攻击、防御、特攻、特防、速度，按等级、个体值、努力值、性格算出。"""
        base, ivs, evs = self.base_stats, self.ivs, self.evs
        hp = math.floor((2 * base[0] + ivs[0] + evs[0] // 4) * self.level / 100) + self.level + 10
        others = (
            math.floor(
                (math.floor((2 * base[i] + ivs[i] + evs[i] // 4) * self.level / 100) + 5)
                * self.nature[i]
            )
            for i in range(1, 6)
        )
        return (hp, *others)

    def name(self, language: str) -> str:
        """宝可梦的名字，没有这种语言的名字就返回 name_id。"""
        return self.names.get(language, self.name_id)

    def ability(self, language: str) -> str:
        """特性名，没有这种语言的名字就返回 ability_name_id。"""
        return self.abilities.get(language, self.ability_name_id)


@dataclass
class Field:
    """场上的天气和场地。"""

    # 场地变化的提示都带「脚下」；消失的提示放在前面，「脚下的青草消失了」里也有「青草」
    TERRAINS: ClassVar[tuple[tuple[tuple[str, ...], str], ...]] = (
        (("消失",), "clear"),
        (("电光",), "electric"),
        (("青草",), "grassy"),
        (("雾气",), "misty"),
        (("奇妙",), "psychic"),
    )
    WEATHERS: ClassVar[tuple[tuple[tuple[str, ...], str], ...]] = (
        (("日照复原", "雨停", "沙暴停止", "冰雹停止"), "clear"),
        (("日照变强",), "sunlight"),
        (("开始下雨",), "rain"),
        (("开始刮沙暴",), "sandstorm"),
        (("开始下冰雹",), "hail"),
    )

    # clear 晴朗无天气、sunlight 大晴天、rain 下雨、sandstorm 沙暴、hail 冰雹
    weather: str = "clear"
    # clear 无场地、electric 电气场地、grassy 青草场地、misty 薄雾场地、psychic 精神场地
    terrain: str = "clear"

    @classmethod
    def change(cls, text: str) -> tuple[str, str] | None:
        """战斗文字是不是天气、场地变化的提示：是就返回 ("terrain" 或 "weather", 变成什么)，不是返回 None。"""
        if "脚下" in text:
            table, kind = cls.TERRAINS, "terrain"
        else:
            table, kind = cls.WEATHERS, "weather"
        for keywords, value in table:
            if any(keyword in text for keyword in keywords):
                return kind, value
        return None

    def update(self, text: str) -> None:
        """按战斗文字里的提示更新天气或场地，不是提示就不变。"""
        change = self.change(text)
        if change is None:
            return
        kind, value = change
        if getattr(self, kind) != value:
            logging.info(f"{'场地' if kind == 'terrain' else '天气'}变成 {value}：{text}")
        setattr(self, kind, value)
