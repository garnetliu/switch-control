"""BattleMenu：轮到自己时的战斗菜单。"""

from collections.abc import Sequence
from pathlib import Path

from control_switch.clients import Screenshot, Template, TextMatcher
from control_switch.games.swsh.screens import LargeDialogMenu
from control_switch.types import Rect


class BattleMenu(LargeDialogMenu):
    """画面右下角的「战斗 / 宝可梦 / 逃走」，自己倒下时第一项是「助威」。不管箭头在哪一项。"""

    description = "战斗菜单"
    ITEMS = 3
    interval = 1.5
    # 箭头左右晃，实测占 x 999～1052、y 494～544（720p），四周留 5 像素
    FIRST_ARROW: Rect = ((994 / 1280, 489 / 720), (1057 / 1280, 549 / 720))
    FIRST_TEXT: Rect = ((0.815, 0.685), (0.895, 0.76))
    ROW_HEIGHT = 77.5 / 720
    # 「逃走」右边跑步的人，只有紫色的线，其余是透明的，不比
    RUN_ICON = Template(Path(__file__).with_name("run_icon.png"))
    # 图标实测占 x 1181～1261、y 646～707（720p），四周留 5 像素
    RUN_ICON_AREA: Rect = ((1176 / 1280, 641 / 720), (1266 / 1280, 712 / 720))
    # 720p 的截图 0.99 以上，1080p 的 0.93 以上
    RUN_ICON_MIN_SCORE = 0.9
    CHEER_TEXT = "助威"
    # 左右和下面的血条对齐，血条实测占 x 457～823（720p）
    OPPONENT_NAME: Rect = ((457 / 1280, 0.02), (823 / 1280, 0.105))

    def is_cheering(self) -> bool:
        """自己倒下了，只能助威。"""
        text = self.screenshot.read_text(self.FIRST_TEXT, label=f"{self.description}的第一项")
        return self.CHEER_TEXT in TextMatcher.normalize(text)

    def opponent(self, names: Sequence[str]) -> str:
        """画面上方对手的名字是 names 里的哪一个。认不出抛 ScreenMismatchError。"""
        label = "对手的名字"
        name = self.screenshot.read_choice(self.OPPONENT_NAME, names, label=label)
        if name is None:
            text = self.screenshot.read_text(self.OPPONENT_NAME, label=label)
            raise self._unreadable(f"{label}，读到的是「{text}」")
        return name

    def _check(self, screenshot: Screenshot) -> bool:
        if not super()._check(screenshot):
            return False
        score = screenshot.similarity(self.RUN_ICON_AREA, self.RUN_ICON, label="「逃走」的图标")
        return score >= self.RUN_ICON_MIN_SCORE
