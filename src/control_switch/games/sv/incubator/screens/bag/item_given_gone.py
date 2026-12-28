"""ItemGivenGone：「携带了」的对话关掉了。"""

from control_switch.clients import Screenshot

from .item_given import ItemGiven


class ItemGivenGone(ItemGiven):
    """下面的对话里没有「携带了」了。"""

    description = "携带了的对话关掉了"

    def _check(self, screenshot: Screenshot) -> bool:
        return not self._has_dialog(screenshot)
