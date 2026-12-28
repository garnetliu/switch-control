"""Sandwich：做三明治吃掉，记下吃的时间。"""

import logging

from control_switch.clients import Switch
from control_switch.flows import Flow
from control_switch.games.sv.flows import (
    ClosePicnic,
    MakeSandwich,
    OpenMainMenu,
    OpenPicnic,
    SaveGame,
)

from ..clients import PLAY_TIME, SaveBlocks
from ..session import OutbreakSession


class Sandwich(Flow[OutbreakSession, Switch, str]):
    """开野餐，做 main.toml 里写的三明治吃掉，结束野餐；开主菜单存档，读游戏时间记下来，返回 check。

    要从野外或者主菜单开始，结束时主菜单开着。
    """

    def __init__(self, sw: OutbreakSession, switch: Switch) -> None:
        super().__init__(sw, switch)
        # OutbreakScript 要读内存，没有内存的机器开设备之后就停了
        assert switch.memory is not None
        self._memory = switch.memory

    def run(self) -> str:
        recipe = self._sw.run_file.sandwich
        OpenPicnic(self._sw, self._switch).run()
        MakeSandwich(self._sw, self._switch, recipe.filling, recipe.condiments).run()
        ClosePicnic(self._sw, self._switch).run()
        # 游戏时间存档时才写进存档块
        OpenMainMenu(self._sw, self._switch).run()
        SaveGame(self._sw, self._switch).run()
        blocks = SaveBlocks.locate(self._memory, self._sw.pkhex, self._sw.config.block_pointer)
        play_time = blocks.read(PLAY_TIME)
        self._sw.run_file.record_sandwich(self._switch.name, play_time)
        logging.info(f"三明治吃好了，游戏时间 {play_time} 秒")
        return "check"
