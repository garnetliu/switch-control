"""SummaryDrawn：资料页右边的宝可梦画出来了。"""

from collections.abc import Sequence

from control_switch.clients import Screenshot
from control_switch.types import Rect

from .summary import Summary


class SummaryDrawn(Summary):
    """资料页上是 name 这一只，右边的宝可梦也画出来了。

    换到下一只时，名字先变，右边先空着，再画出来。
    """

    description = "资料页右边的宝可梦画出来了"
    stable_count = 2
    POKEMON: Rect = ((0.60, 0.22), (0.97, 0.88))
    # 空着的不到 18，画出来的 48 以上
    MIN_SPREAD = 30.0

    def __init__(self, names: Sequence[str], name: str):
        """names 见 Summary；name 是要等的这一只，资料页上写的名字。"""
        super().__init__(names)
        self._name = name

    def _check(self, screenshot: Screenshot) -> bool:
        spread = screenshot.color_spread(self.POKEMON, label=self.description)
        return (
            spread >= self.MIN_SPREAD
            and super()._check(screenshot)
            and self._read_name(screenshot) == self._name
        )
