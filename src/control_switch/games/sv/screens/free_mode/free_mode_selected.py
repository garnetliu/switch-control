"""FreeModeSelected：自由模式的列表里选着某一样。"""

from control_switch.clients import Screenshot
from control_switch.types import Rect

from .free_mode import FreeMode


class FreeModeSelected(FreeMode):
    """自由模式，左边列表里黄色的那一行写的是 name，一个字都不差。

    列表一屏 10 行，光标那一行整行是黄色；翻到别处时光标停在哪一行都有可能，所以每行都看。
    """

    # 第一行的上边、每行的高度，一屏几行
    FIRST_ROW_TOP = 0.171
    ROW_HEIGHT = 0.0736
    ROWS = 10
    # 一行里黄色底的范围、名字的范围（左右）
    ROW_X = (0.043, 0.458)
    NAME_X = (0.10, 0.36)
    # 黄色占比超过 CURSOR_MIN 的那一行是光标
    CURSOR_MIN = 0.3
    # 按一下十字键之后多看一会儿再补按：截图慢一拍时补按会多走一格，要转一整圈回来
    interval = 0.6

    def __init__(self, name: str) -> None:
        super().__init__()
        self.name = name
        self.description = f"自由模式选着{name}"

    def _row(self, index: int, x: tuple[float, float]) -> Rect:
        top = self.FIRST_ROW_TOP + self.ROW_HEIGHT * index
        return ((x[0], top + 0.008), (x[1], top + self.ROW_HEIGHT - 0.008))

    def _check(self, screenshot: Screenshot) -> bool:
        if not super()._check(screenshot):
            return False
        for index in range(self.ROWS):
            yellow = screenshot.color_ratio(
                self._row(index, self.ROW_X), (20, 150, 180), (35, 255, 255), label="列表的光标"
            )
            if yellow > self.CURSOR_MIN:
                # 名字要完全一样：「秘传：甜味料」和「秘传：辣味料」只差一个字，按相似度比会认错
                return screenshot.has_text(
                    self._row(index, self.NAME_X), self.name, 1.0, label="光标那一行的名字"
                )
        return False
