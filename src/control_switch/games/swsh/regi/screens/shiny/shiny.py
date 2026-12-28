"""Shiny：对战开场的闪光动画。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect

from ...clients import BlobFinder
from ...types import Blob


class Shiny(Screen):
    """野生宝可梦出场时的闪光动画，星星和方块各一个类。对战菜单出来之后没有这个动画。"""

    # 对手周围：画面右半边，不含最上面和下面的对话框
    AREA: Rect = ((0.5, 0.05), (1.0, 0.75))
    # 闪光的图案比背景亮，灰度不低于它的才看
    MIN_BRIGHTNESS = 215

    def _bright_blobs(self, screenshot: Screenshot) -> list[Blob]:
        """对手周围的亮块，闪光的图案就在里面。"""
        return BlobFinder(self.AREA, self.MIN_BRIGHTNESS).find(screenshot, label=self.description)
