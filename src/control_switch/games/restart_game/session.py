"""RestartGameSession：重启游戏这个脚本的一次运行。"""

from pathlib import Path

from control_switch.clients import Device
from control_switch.config import BaseConfig
from control_switch.session import Session

from .config import RestartGameConfig
from .flows import RestartGame


class RestartGameSession(Session):
    """重启这次运行 team 里每台机器上的游戏，回到游戏里可以操作为止。

    只用取图和按键，不要求读内存；游戏可能已经崩了，不检查游戏。极巨大冒险途中重启下次要付极矿石罚款。
    main.toml 里只有 script 和 team。
    """

    NAME = "restart_game"

    def __init__(self, config: type[BaseConfig] = RestartGameConfig, *, directory: Path):
        super().__init__(config, directory=directory)

    def run_machine(self, device: Device) -> None:
        RestartGame(self, device).run()
