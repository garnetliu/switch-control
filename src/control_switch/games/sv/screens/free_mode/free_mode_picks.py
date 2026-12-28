"""FreeModePicks：自由模式里选签子的列表。"""

from control_switch.clients import Screenshot

from .free_mode import FreeMode


class FreeModePicks(FreeMode):
    """自由模式，左边列表的标题是「三明治签」。"""

    description = "自由模式选签子的列表"

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and self._list_is(screenshot, "三明治签")
