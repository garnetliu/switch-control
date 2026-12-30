"""Summary：抓到的宝可梦的资料页。"""

from collections.abc import Sequence

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class Summary(Screen):
    """左边第一行是「名字」，下面白条的最左边，闪光的有红色的星星。名字认不出来的不算。"""

    description = "资料页"
    # 按 A 到资料页出来最慢 1.72 秒
    interval = 2.5
    LABEL: Rect = ((0.05, 0.11), (0.17, 0.19))
    LABEL_TEXT = "名字"
    # 只框写名字的白格，按最长的 5 个字留
    NAME: Rect = ((0.23, 0.12), (0.421, 0.175))
    STAR: Rect = ((0.075, 0.53), (0.105, 0.58))
    # 星星占这一块多少才是闪光
    MIN_STAR = 0.04
    MAX_STAR = 0.4

    def __init__(self, names: Sequence[str]):
        """names：全部宝可梦在画面上写的名字，名字从里面认。"""
        self._names = names

    def name(self) -> str:
        """是哪只，画面上写的名字，不带样子。"""
        name = self._read_name(self.screenshot)
        assert name is not None
        return name

    def star_ratio(self) -> float:
        """星星那一块里有颜色的占多少，0 到 1。"""
        return self.screenshot.color_ratio(
            self.STAR, (0, 100, 20), (180, 255, 255), label="闪光的星星"
        )

    def is_shiny(self) -> bool:
        return self.MIN_STAR < self.star_ratio() <= self.MAX_STAR

    def _read_name(self, screenshot: Screenshot) -> str | None:
        """名字是 names 里的哪一个，认不出是 None。"""
        return screenshot.read_choice(self.NAME, self._names, label="资料页的名字")

    def _check(self, screenshot: Screenshot) -> bool:
        label = screenshot.read_text(self.LABEL, label=self.description)
        return (
            self._match_text(label, (self.LABEL_TEXT,)) is not None
            and self._read_name(screenshot) is not None
        )
