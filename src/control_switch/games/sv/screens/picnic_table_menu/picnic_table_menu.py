"""PicnicTableMenu：野餐时对着桌子按 A 出来的菜单，选着「做料理」。"""

from pathlib import Path

from control_switch.clients import Screenshot, Template
from control_switch.screens import Screen
from control_switch.types import Rect


class PicnicTableMenu(Screen):
    """右边的菜单，「做料理」那一行是黄色的。

    一起出来的「是野餐组合！」那句对话还在打字时，按 A 只把字打完，菜单不动，要再按。
    """

    description = "桌子的菜单选着做料理"
    # 做料理那一行：模板在截图上 ((948, 240), (1158, 290))（720p），每边放宽 6 像素找
    COOK_ROW = Template(Path(__file__).with_name("table_menu_cook.png"))
    COOK_ROW_AREA: Rect = ((942 / 1280, 234 / 720), (1164 / 1280, 296 / 720))
    MIN_SIMILARITY = 0.93
    interval = 1.5

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            screenshot.similarity(self.COOK_ROW_AREA, self.COOK_ROW, label="做料理那一行")
            >= self.MIN_SIMILARITY
        )
