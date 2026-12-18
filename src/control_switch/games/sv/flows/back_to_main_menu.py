"""BackToMainMenu：按 B 退回主菜单。"""

from control_switch.screens import Screen

from ..screens import MainMenu, Overworld
from .back_to_overworld import BackToOverworld
from .open_main_menu import OpenMainMenu


class BackToMainMenu(BackToOverworld):
    """和 BackToOverworld 一样往回退，中途到了主菜单就停下，不把它关掉；退到野外就打开主菜单。结束时主菜单开着。"""

    def run(self) -> None:
        if isinstance(self._back(), Overworld):
            OpenMainMenu(self._sw, self._device).run()

    def _arrivals(self) -> tuple[Screen, ...]:
        return Overworld(), MainMenu()
