"""极巨大冒险用的 Session：还带着这一局的状态、游戏数据和 PK8 读取。"""

from pathlib import Path

from control_switch.clients import Pkhex
from control_switch.device import Devices
from control_switch.games.swsh.pk8 import Pk8Reader
from control_switch.session import Session
from control_switch.settings import Settings

from .game_config import GameConfig
from .game_data import GameData
from .game_state import GameState
from .samples import NoSamples, Samples


class LairSession(Session):
    """步骤里用 sw.config、sw.game、sw.data 取；要游戏里的数据调 readers.py，sw.pk8 只给 memory.py 用。
    sw.samples 是采样本的接口，平时是什么都不做的 NoSamples。"""

    config: GameConfig

    def __init__(self, settings: Settings, devices: Devices):
        super().__init__(GameConfig(), settings, devices)
        self.game = GameState(
            self.config,
            self.config.game_state_dir / f"game.{settings.switch}.yaml",
            keep_path=self.config.keep_path,
        )
        self.data = GameData(self.config)
        self.samples: Samples = NoSamples()
        self.pk8 = Pk8Reader(
            Pkhex(settings.pkhex_api_url), lambda address, size: self.memory.peek(address, size)
        )

    def log_folder(self, name: str) -> Path:
        """日志目录下这台机器自己的文件夹：log_dir/名字/机器名。几台机器同时跑时截图不混在一起，清日志也只清自己的。"""
        return self.config.log_dir / name / self.switch
