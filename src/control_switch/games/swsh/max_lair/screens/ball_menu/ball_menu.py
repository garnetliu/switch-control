"""BallMenu：选用什么球抓。"""

import re

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import LargeDialogMenu
from control_switch.types import Rect

from ...types import BALLS


class BallMenu(LargeDialogMenu):
    """画面右下角的球，上面是名字和数量，按左、右换一种，下面只有「使用」一项。"""

    description = "选球"
    ITEMS = 1
    # 选「捕捉」按 A 之后平均 0.47 秒菜单才变，补按早了会把球直接扔出去
    interval = 1.0
    # 箭头左右晃，实测占 x 855～910、y 600～650（720p），四周留 5 像素
    FIRST_ARROW: Rect = ((850 / 1280, 595 / 720), (915 / 1280, 655 / 720))
    ROW_HEIGHT = 0.0
    # 上下不能框到黑条外面：黑条在 720p 上是 y 446～493，下面紧挨着白色的说明框，
    # 框到一条白边会多读出「_」，名字就对不上了；字占 y 457～483
    NAME: Rect = ((0.70, 0.63), (0.88, 0.68))
    # 右边不能框到换球的箭头：实测「×999」最右到 x 0.949，箭头从 0.964 起
    COUNT: Rect = ((0.88, 0.62), (0.955, 0.69))

    def ball(self) -> str:
        """现在是哪种球，没读到是空的。"""
        return self._read_ball(self.screenshot)

    def count(self) -> int | None:
        """现在这种球还有几个，写的是「×135」，没读到是 None。"""
        digits = re.sub(r"\D", "", self.screenshot.read_text(self.COUNT, label="球的数量"))
        return int(digits) if digits else None

    def _read_ball(self, screenshot: Screenshot) -> str:
        return screenshot.read_choice(self.NAME, BALLS, label="球的名字") or ""
