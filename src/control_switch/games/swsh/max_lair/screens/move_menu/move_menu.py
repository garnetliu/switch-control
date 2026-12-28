"""MoveMenu：在招式列表上选招式。"""

from pathlib import Path

from control_switch.clients import Screenshot, Template
from control_switch.games.swsh.screens import LargeDialogMenu
from control_switch.types import Rect

from .move_list import MoveList


class MoveMenu(MoveList, LargeDialogMenu):
    """画面右下角的招式，光标在一个招式上。极巨化之后换成极巨招式，也是这个画面。

    一共 4 行，招式不满 4 个的靠下排：只有「变身」的百变怪，「变身」在第 3 行（从 0 数）。
    """

    description = "招式列表，光标在招式上"
    ITEMS = 4
    # 按 A 到列表和光标画出来平均不到 0.94 秒，按早了会直接选中招式
    interval = 1.8
    FIRST_ARROW: Rect = ((0.635, 0.59), (0.70, 0.69))
    ROW_HEIGHT = 0.0975
    # 每个招式右边写 PP 的那一格，整块在黑底上。能选的招式这一格是黑底、亮的字，黑色占 0.70 以上；
    # PP 是 0 的招式整条变成半透明的，透出后面的场景，黑色不到 0.4（2026-12-28 存下来的图上量的）。
    # 不读上面的字：PP 是 0 时字是暗红色的，读不出来（2026-12-28 living 当成还有 PP，选了它）
    FIRST_PP: Rect = ((0.905, 0.618), (0.973, 0.672))
    MIN_PP_BLACK = 0.6
    # 最后一行招式的名字
    LAST_NAME: Rect = ((0.715, 0.905), (0.835, 0.96))
    TRANSFORM = "变身"
    # 极巨化按钮在招式列表左边，是深红色的圆，上半部分是标志，下半部分写着「极巨化」。
    # 能极巨化时标志是白色的，还不能的时候按钮一样、标志是暗的，有人极巨化了就没有按钮。
    # dynamax_button.png 是能极巨化时的按钮（720p 上圆心 (760, 626)、半径 62），圆外是透明的，
    # 光标移到按钮上时盖住的左边那一小块也是透明的。
    # 转成灰度比，存下来的图上：能极巨化 0.98 以上，标志是暗的最高 0.52，没有按钮最高 0.41。
    # 只看标志那一块白不白会认错：没有按钮的时候，电气场地的闪电闪到这一块也是白的（2026-12-28 lite 认错过）
    DYNAMAX_BUTTON = Template(Path(__file__).with_name("dynamax_button.png"))
    DYNAMAX_AREA: Rect = ((690 / 1280, 556 / 720), (831 / 1280, 697 / 720))
    MIN_DYNAMAX_SCORE = 0.75

    def row(self, index: int, count: int) -> int:
        """一共 count 个招式时，第 index 个在第几行。"""
        return self.ITEMS - count + index

    def usable(self, count: int) -> tuple[bool, ...]:
        """一共 count 个招式时，每个现在能不能选：PP 用完的不能选。只看有招式的那几行。"""
        return tuple(self._is_usable(self.row(index, count)) for index in range(count))

    def only_transform(self) -> bool:
        """是不是只有「变身」一个招式：最后一行的名字正好是「变身」。

        要整个一样才算，差一个字也算的话「替身」会被认成「变身」。
        """
        name = self.screenshot.read_text(self.LAST_NAME, label="最后一个招式的名字")
        return name == self.TRANSFORM

    def can_dynamax(self) -> bool:
        """现在能不能极巨化：招式列表左边有极巨化按钮，并且按钮上的标志是亮的。"""
        score = self.screenshot.similarity(
            self.DYNAMAX_AREA, self.DYNAMAX_BUTTON, label="极巨化按钮", gray=True
        )
        return score >= self.MIN_DYNAMAX_SCORE

    def _is_usable(self, row: int) -> bool:
        """第 row 行的招式能不能选。这一行要有招式。"""
        black = self.screenshot.color_ratio(
            self._row(self.FIRST_PP, row), (0, 0, 0), (180, 255, 60), label="PP 的黑底"
        )
        return black >= self.MIN_PP_BLACK

    def _check(self, screenshot: Screenshot) -> bool:
        return self._selected(screenshot) is not None and super()._check(screenshot)
