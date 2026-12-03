"""极巨大冒险用的 Session：还带着这一局的状态、游戏数据和 PK8 读取。"""

from control_switch.clients import Pkhex
from control_switch.device import Devices
from control_switch.games.swsh.pk8 import Pk8Reader
from control_switch.session import Session
from control_switch.settings import Settings

from .game_config import GameConfig
from .game_data import GameData
from .game_state import GameState


class LairSession(Session):
    """步骤里用 sw.config、sw.game、sw.data 取；要游戏里的数据调 readers.py，sw.pk8 只给 memory.py 用。"""

    config: GameConfig

    def __init__(self, settings: Settings, devices: Devices):
        super().__init__(GameConfig(), settings, devices)
        self.game = GameState(self.config, keep_path=self.config.keep_path)
        self.data = GameData(self.config)
        self.pk8 = Pk8Reader(
            Pkhex(settings.pkhex_api_url), lambda address, size: self.memory.peek(address, size)
        )
