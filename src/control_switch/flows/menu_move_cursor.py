"""MenuMoveCursor：把菜单的箭头移到某一项。"""

from functools import partial

from control_switch.clients import FlowError, RunFile, Switch
from control_switch.config import BaseConfig
from control_switch.screens import Menu, MenuCursorMoved
from control_switch.session import Session
from control_switch.types import Button

from .flow import Flow


class MenuMoveCursor(Flow[Session[BaseConfig, RunFile], Switch, None]):
    """把 menu 的箭头移到第 target 项。先等菜单出来，读出箭头在第几项、菜单一共几项，
    菜单首尾相接，往近的那边按（一样近按上），每按一下都等箭头离开原来那一项，再按新的位置决定下一下。
    最多按菜单的项数那么多下，还没到抛 FlowError。
    """

    def __init__(self, sw: Session[BaseConfig, RunFile], switch: Switch, menu: Menu, target: int):
        super().__init__(sw, switch)
        self._menu = menu
        self._target = target

    def run(self) -> None:
        controller = self._switch.controller
        start = MenuCursorMoved(self._menu, None)
        self.wait_for(start)
        current = start.cursor()
        items = self._menu.items()
        for _ in range(items):
            if current == self._target:
                return
            button: Button = "DUP" if (current - self._target) % items <= items // 2 else "DDOWN"
            moved = self.press_until(
                partial(controller.click, button, 0), MenuCursorMoved(self._menu, current)
            )
            current = moved.cursor()
        if current != self._target:
            raise FlowError(
                f"{self._menu.description}的箭头按了 {items} 下，"
                f"还是没到第 {self._target} 项，现在在第 {current} 项",
                self._grab(),
            )
