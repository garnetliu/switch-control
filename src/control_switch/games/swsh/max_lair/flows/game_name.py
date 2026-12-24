"""GameName：这台机器开着的是剑还是盾。"""

import logging
from collections.abc import Mapping
from typing import ClassVar

from control_switch.clients import FlowError, Memory, Switch
from control_switch.flows import Flow, OpenHome, ReturnToGame
from control_switch.screens import HomeMenuGameRunning

from ..clients import Reader
from ..session import MaxLairSession
from ..types import Game


class GameName(Reader[Game], Flow[MaxLairSession, Switch, Game]):
    """这台机器开着的是剑还是盾，每台都读自己的，不存。开着别的游戏时抛 FlowError。

    要从游戏里开始，结束时也在游戏里。看画面读的按 HOME 到 HOME 菜单，读图标上面的名字，再回到游戏；
    不是剑盾就停在 HOME 菜单抛错，存下来的图上看得到开着的是哪个游戏。
    """

    # 每台机器开着的可能不一样
    ONE_READER = False
    # 剑、盾的 Title ID
    _TITLE_IDS: ClassVar[Mapping[str, Game]] = {
        "0100ABF008968000": Game.SWORD,
        "01008DB008C2C000": Game.SHIELD,
    }

    def __init__(self, sw: MaxLairSession, switch: Switch):
        Flow.__init__(self, sw, switch)
        Reader.__init__(self, sw.shared, switch)

    def run(self) -> Game:
        game = self.read()
        # 读不出来的已经抛 FlowError 了
        assert game is not None
        return game

    def _read_memory(self, memory: Memory) -> Game:
        title_id = memory.title_id().strip().upper()
        logging.info(f"开着的游戏的 Title ID：{title_id}")
        return self._require_swsh(self._TITLE_IDS.get(title_id))

    def _read_screen(self) -> Game:
        OpenHome(self._sw, self._switch).run()
        home = self.detect(HomeMenuGameRunning(), required=True)
        game = self._require_swsh(home.game_name(Game))
        ReturnToGame(self._sw, self._switch).run()
        return game

    def _require_swsh(self, game: Game | None) -> Game:
        """game 是认出来的剑或盾，都不是（None）时抛 FlowError。"""
        if game is None:
            raise FlowError(f"{self._switch.name} 开着的不是剑盾", self._grab())
        logging.info(f"开着的是{game}")
        return game
