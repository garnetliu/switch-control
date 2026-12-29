"""BattleMenuTeam：战斗菜单上队伍的图标都画好了。"""

from typing import ClassVar

from control_switch.clients import Screenshot
from control_switch.types import Hsv, Rect

from ...clients import PokemonData
from .battle_menu import BattleMenu


class BattleMenuTeam(BattleMenu):
    """战斗菜单，左上角三张队友的卡片都画好了，左下角是自己的。四只各是谁从图标认。

    位置是在一个人打的 1080p 截图上量的（旧脚本 2026-12 存的图），写成 720p 的像素；组队时的没有图，没核对过。
    """

    description = "战斗菜单上队伍的图标"
    # 左上角三张队友卡片上的图标，从上往下；左下角自己的图标。队友的四周都留了挪动的位置
    ALLY_ICONS: tuple[Rect, ...] = (
        ((5 / 1280, 15 / 720), (88 / 1280, 79 / 720)),
        ((5 / 1280, 84 / 720), (88 / 1280, 148 / 720)),
        ((5 / 1280, 153 / 720), (88 / 1280, 217 / 720)),
    )
    # 自己的：左、上、下是卡片白底的边，右边到名字前面。全部租借宝可梦没极巨化时的图标都装得下
    OWN_ICON: Rect = ((0, 616 / 720), (83 / 1280, 696 / 720))
    # 画好的卡片是白底，实测图标的框里白色最少占 0.64（40 张）
    WHITE: ClassVar[tuple[Hsv, Hsv]] = ((0, 0, 200), (180, 50, 255))
    MIN_WHITE = 0.5
    # 队友倒下时图标的框是一整块蓝，RGB (0, 99, 156)，颜色照 main 的写法，这里没有图核对过
    FAINTED: ClassVar[tuple[Hsv, Hsv]] = ((95, 200, 120), (108, 255, 190))
    MIN_FAINTED = 0.5
    # 最像的那只至少多像、比第二像的至少高多少才算认出来。实测 60 张自己的图标：
    # 认对的 44 张最低 0.849、最少高 0.044；认错的 16 张都是极巨化时的，最多高 0.038
    MIN_SCORE = 0.84
    MIN_GAP = 0.04

    def own(self, data: PokemonData) -> str:
        """左下角自己的是哪只，返回 name_id，没认出来是空的。"""
        return self._pokemon(self.OWN_ICON, data, "自己的图标")

    def allies(self, data: PokemonData) -> tuple[str, ...]:
        """左上角三个队友从上往下各是哪只，返回 name_id，没认出来（倒下了的也是）是空的。"""
        return tuple(self._pokemon(area, data, "队友的图标") for area in self.ALLY_ICONS)

    def _pokemon(self, area: Rect, data: PokemonData, label: str) -> str:
        """area 里的图标最像哪只租借宝可梦。"""
        scores = sorted(
            (
                (max(self.screenshot.similarity(area, icon, label=label) for icon in icons), name)
                for name, icons in data.icons.items()
            ),
            reverse=True,
        )
        (best, name), (second, _) = scores[:2]
        return name if best >= self.MIN_SCORE and best - second >= self.MIN_GAP else ""

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and all(
            screenshot.color_ratio(area, *self.WHITE, label="队友的卡片") >= self.MIN_WHITE
            or screenshot.color_ratio(area, *self.FAINTED, label="队友的卡片") >= self.MIN_FAINTED
            for area in self.ALLY_ICONS
        )
