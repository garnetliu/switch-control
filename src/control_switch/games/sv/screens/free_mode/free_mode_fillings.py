"""FreeModeFillings：自由模式里馅料的列表。"""

from control_switch.clients import Screenshot

from .free_mode import FreeMode


class FreeModeFillings(FreeMode):
    """自由模式，左边列表的标题是「馅料」。"""

    description = "自由模式馅料的列表"

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and self._list_is(screenshot, "馅料")
