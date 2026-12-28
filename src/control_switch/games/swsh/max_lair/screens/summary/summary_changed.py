"""SummaryChanged：资料页换成了另一只。"""

from control_switch.clients import Screenshot

from .summary import Summary


class SummaryChanged(Summary):
    """资料页上的名字不是 before 了。"""

    description = "资料页换成另一只"

    def __init__(self, before: str):
        """before 是换之前的名字。"""
        self._before = before

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and self._read_name(screenshot) != self._before
