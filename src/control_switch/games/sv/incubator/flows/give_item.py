"""GiveItem：让光标所在的宝可梦带上包包里的道具。"""

from control_switch.flows import Flow
from control_switch.games.sv.screens import Dialog

from ..clients import IncubatorSwitch
from ..screens import BagItem, BagItemChanged, BagPocket, BoxTabSelected, ItemGiven, ItemGivenGone
from ..session import IncubatorSession
from .switch_tab import SwitchTab


class GiveItem(Flow[IncubatorSession, IncubatorSwitch, None]):
    """光标所在的宝可梦没带持有物，让它带上包包「道具」口袋里的 item，做完停在「持有物」模式。

    「持有物」模式按 A 出菜单（携带、取消），选「携带」进包包。包包每次都从第一个口袋打开，
    按右换到「道具」口袋，往下一个个看选中的道具名找到 item，按 A 出小菜单（携带、取消），再按 A，
    出「让宝可梦携带了……」的对话，按 A 关掉，按 B 回到盒子。
    """

    POCKET = "道具"
    # 一个口袋里最多看多少个道具
    LIMIT = 400

    def __init__(self, sw: IncubatorSession, switch: IncubatorSwitch, item: str):
        super().__init__(sw, switch)
        self._item = item

    def run(self) -> None:
        controller = self._switch.controller
        SwitchTab(self._sw, self._switch, 1).run()
        self.press_until(lambda: controller.click("A", 0), Dialog())
        # 光标默认在第 0 行「携带」
        self.press_until(lambda: controller.click("A", 0), BagPocket())
        self.press_until(lambda: controller.click("DRIGHT", 0), BagPocket(self.POCKET))
        self._find_item()
        # 第一下 A 出小菜单，第二下 A 选「携带」
        self.press_until(lambda: controller.click("A", 0), ItemGiven())
        self.press_until(lambda: controller.click("A", 0), ItemGivenGone())
        self.press_until(lambda: controller.click("B", 0), BoxTabSelected(1))

    def _find_item(self) -> None:
        """在口袋里往下找到 item；转了一圈回到第一个还没有，或者看了 LIMIT 个还没有，抛 RuntimeError。"""
        controller = self._switch.controller
        first = self.read_value(BagItem())
        current = first
        for _ in range(self.LIMIT):
            if self._item in current:
                return
            changed = self.press_until(
                lambda: controller.click("DDOWN", 0), BagItemChanged(current)
            )
            # 等到了就读到了值
            assert changed.value is not None
            current = changed.value
            if current == first:
                raise RuntimeError(f"包包的「{self.POCKET}」口袋里没有{self._item}")
        raise RuntimeError(f"包包的「{self.POCKET}」口袋里看了 {self.LIMIT} 个也没找到{self._item}")
