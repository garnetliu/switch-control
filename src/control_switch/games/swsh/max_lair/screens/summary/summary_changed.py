"""SummaryChanged：资料页换成了另一只。"""

from collections.abc import Sequence

from control_switch.clients import Screenshot

from .summary import Summary


class SummaryChanged(Summary):
    """资料页上的名字不是 before 了。"""

    description = "资料页换成另一只"

    def __init__(self, names: Sequence[str], before: str):
        """names 见 Summary；before 是换之前的名字。"""
        super().__init__(names)
        self._before = before

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and self._read_name(screenshot) != self._before
