"""FreeModeChosen：自由模式里已经挑了几样。"""

from control_switch.clients import Screenshot

from .free_mode import FreeMode


class FreeModeChosen(FreeMode):
    """自由模式，右下角放挑好的东西的格子里，有 count 格放了东西。

    馅料 6 格、调味料 4 格排成一行。空格子是暗的，放了东西的格子有亮色的边和图标，
    亮的像素（V 200 以上）实测放了的 0.18 到 0.31，空的 0。
    """

    # 第一格的左边、格子的间隔和宽、上下；调味料的第一格从哪里开始
    FILLING_LEFT = 646 / 1280
    CONDIMENT_LEFT = 1016 / 1280
    SLOT_STEP = 60 / 1280
    SLOT_WIDTH = 52 / 1280
    SLOT_Y = (586 / 720, 638 / 720)
    FILLING_SLOTS = 6
    CONDIMENT_SLOTS = 4
    FILLED_MIN = 0.1
    interval = 1.0

    def __init__(self, count: int) -> None:
        super().__init__()
        self.count = count
        self.description = f"自由模式挑了 {count} 样"

    def _check(self, screenshot: Screenshot) -> bool:
        if not super()._check(screenshot):
            return False
        lefts = [self.FILLING_LEFT + self.SLOT_STEP * i for i in range(self.FILLING_SLOTS)] + [
            self.CONDIMENT_LEFT + self.SLOT_STEP * i for i in range(self.CONDIMENT_SLOTS)
        ]
        filled = sum(
            screenshot.color_ratio(
                ((left, self.SLOT_Y[0]), (left + self.SLOT_WIDTH, self.SLOT_Y[1])),
                (0, 0, 200),
                (180, 255, 255),
                label="挑好的格子",
            )
            > self.FILLED_MIN
            for left in lefts
        )
        return filled == self.count
