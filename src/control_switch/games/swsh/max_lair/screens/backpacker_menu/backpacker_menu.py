"""BackpackerMenu：背包客给选的五样道具。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class BackpackerMenu(Screen):
    """右边蓝色的底上写着五样道具。选完之后还会留几秒，也算。"""

    description = "背包客的道具"
    # 道具右边空着的蓝色
    BLUE: Rect = ((0.75, 0.2), (0.95, 0.6))
    MIN_BLUE = 0.94
    ITEMS = 5
    FIRST_TEXT: Rect = ((0.549, 0.11), (0.745, 0.16))
    ROW_HEIGHT = 0.08

    def items(self) -> tuple[str, ...]:
        """五样道具的名字，从上往下，原样返回，可能有读错的字。"""
        (left, top), (right, bottom) = self.FIRST_TEXT
        return tuple(
            self.screenshot.read_text(
                ((left, top + self.ROW_HEIGHT * item), (right, bottom + self.ROW_HEIGHT * item)),
                label="背包客的道具",
            ).strip()
            for item in range(self.ITEMS)
        )

    def _check(self, screenshot: Screenshot) -> bool:
        blue = screenshot.color_ratio(
            self.BLUE, (80, 230, 230), (120, 255, 255), label=self.description
        )
        return blue > self.MIN_BLUE
