"""DialogBattleText：战斗里的一句话。"""

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import ClassVar

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import DialogBlackAll

from ...types import Field, Terrain, Weather


class DialogBattleText(DialogBlackAll):
    """战斗里占满左右的黑色对话框，写着新的一句话。"""

    description = "战斗里的一句话"
    # 从出完招等到下一句：要等四个人都选好
    timeout = 300.0
    # 说场地的都有「脚下」，后面写的是哪种场地；没有了也写着是哪种，先看「消失」
    TERRAIN_TEXT = "脚下"
    TERRAINS: ClassVar[Mapping[str, Terrain | None]] = {
        "消失": None,
        "电光": "electric",
        "青草": "grassy",
        "雾气": "misty",
        "奇妙": "psychic",
    }
    # 只写不会读错的字：「日照」会读成「白照」「曰照」，「冰雹」会读成「冰電」
    WEATHERS: ClassVar[Mapping[str, Weather | None]] = {
        "照复原": None,
        "雨停": None,
        "沙暴停止": None,
        "不下了": None,
        "照变强": "sunlight",
        "开始下雨": "rain",
        "开始刮沙暴": "sandstorm",
        "开始下冰": "hail",
    }

    def __init__(self, last: str = ""):
        """last 是上一句，用 text 读的；还是这一句的不算。"""
        self._last = last

    def text(self) -> str:
        """写着的话，两行中间用「 / 」隔开，例如「凛香的直冲熊使出了 / 十字劈！」。"""
        return self._read(self.screenshot)

    def is_win(self) -> bool:
        """打赢了：第二行写的是「现在是使用精灵球的好机会！」，读错一个字、少一个字也算。"""
        return (
            self.screenshot.read_choice(
                self.TEXT_AREAS[1], ("现在是使用精灵球的好机会！",), label="是不是打赢了"
            )
            is not None
        )

    def fainted(self, names: Sequence[str]) -> str | None:
        """倒下的是 names 里的哪只：第一行里有「的＋名字＋倒下」，例如「凛香的直冲熊倒下了！」，都不是返回 None。

        names 是游戏里写的名字。前面训练家的名字、后面的「了！」不比：字是一个一个出来的，会读到少了后面一两个字的。
        """
        choices = {f"的{name}倒下": name for name in names}
        found = self.screenshot.read_choice(
            self.TEXT_AREAS[0], tuple(choices), label="是不是倒下了", part=True
        )
        return None if found is None else choices[found]

    def has_gas(self) -> bool:
        """有化学变化气体特性的宝可梦上场了：第一行写的是「周围充满了化学变化气体！」。"""
        return (
            self.screenshot.read_choice(
                self.TEXT_AREAS[0], ("周围充满了化学变化气体！",), label="是不是有化学变化气体"
            )
            is not None
        )

    def change_field(self, field: Field) -> Field:
        """field 按写着的变了之后，例如「开始刮沙暴了！」「脚下的电光消失不见了！」；写的不是天气、场地的不变。"""
        text = self.text()
        if self.TERRAIN_TEXT in text:
            for word, terrain in self.TERRAINS.items():
                if word in text:
                    return replace(field, terrain=terrain)
            return field
        for word, weather in self.WEATHERS.items():
            if word in text:
                return replace(field, weather=weather)
        return field

    def _texts_match(self, screenshot: Screenshot) -> bool:
        """有字，并且不是上一句。对话框刚出来时有一会儿没有字。"""
        text = self._read(screenshot)
        return bool(text) and not self._is_last(text)

    def _is_last(self, text: str) -> bool:
        """text 是不是上一句，读错一个字也算。两边都比：只读出第一行的，和读全了的不是同一句。"""
        return (
            self._match_text(text, (self._last,)) is not None
            and self._match_text(self._last, (text,)) is not None
        )

    def _read(self, screenshot: Screenshot) -> str:
        lines = (screenshot.read_text(area, label=self.description) for area in self.TEXT_AREAS)
        return " / ".join("".join(line.split()) for line in lines if line.strip())
