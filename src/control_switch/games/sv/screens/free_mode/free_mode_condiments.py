"""FreeModeCondiments：自由模式里调味料的列表。"""

from control_switch.clients import Screenshot

from .free_mode import FreeMode


class FreeModeCondiments(FreeMode):
    """自由模式，左边列表的标题是「调味料」。"""

    description = "自由模式调味料的列表"

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and self._list_is(screenshot, "调味料")
