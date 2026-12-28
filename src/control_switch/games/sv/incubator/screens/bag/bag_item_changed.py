"""BagItemChanged：包包里选中了别的道具。"""

from control_switch.clients import Screenshot

from .bag_pocket import BagPocket


class BagItemChanged(BagPocket):
    """name 口袋里选中的道具读得出来，并且不是 last。"""

    interval = 0.5

    def __init__(self, name: str, last: str):
        super().__init__(name)
        self._last = last
        self.description = f"包包的「{name}」口袋换了选中的道具"

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and self._item(screenshot) not in ("", self._last)
