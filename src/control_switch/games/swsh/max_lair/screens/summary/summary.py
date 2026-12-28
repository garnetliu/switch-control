"""Summary：抓到的宝可梦的资料页。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class Summary(Screen):
    """左边第一行是「名字」，下面白条的最左边，闪光的有红色的星星。"""

    description = "资料页"
    # 名字和星星都画完了再判断，免得漏掉闪光
    stable_count = 3
    interval = 1.5
    LABEL: Rect = ((0.05, 0.11), (0.17, 0.19))
    LABEL_TEXT = "名字"
    # 只框写名字的白格，按最长的 5 个字留
    NAME: Rect = ((0.23, 0.12), (0.421, 0.175))
    STAR: Rect = ((0.075, 0.53), (0.105, 0.58))
    # 星星占这一块多少才是闪光
    MIN_STAR = 0.04
    MAX_STAR = 0.4

    def name(self) -> str:
        """画面上写的名字。"""
        return self._read_name(self.screenshot)

    def star_ratio(self) -> float:
        """星星那一块里有颜色的占多少，0 到 1。"""
        return self.screenshot.color_ratio(
            self.STAR, (0, 100, 20), (180, 255, 255), label="闪光的星星"
        )

    def is_shiny(self) -> bool:
        return self.MIN_STAR < self.star_ratio() <= self.MAX_STAR

    def _read_name(self, screenshot: Screenshot) -> str:
        return screenshot.read_text(self.NAME, label="资料页的名字").strip()

    def _check(self, screenshot: Screenshot) -> bool:
        label = screenshot.read_text(self.LABEL, label=self.description)
        return self._match_text(label, (self.LABEL_TEXT,)) is not None and bool(
            self._read_name(screenshot)
        )
