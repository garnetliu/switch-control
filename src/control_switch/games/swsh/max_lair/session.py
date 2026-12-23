"""MaxLairSession：极巨大冒险这次运行的状态。"""

from pathlib import Path

from control_switch.session import Session

from .clients import SharedData
from .config import MaxLairConfig


class MaxLairSession(Session[MaxLairConfig]):
    """极巨大冒险这次运行的状态：所有机器共用的数据 shared。main.toml 里只有 script 和 team，team 的第一台是房主。"""

    def __init__(self, *, directory: Path):
        super().__init__(directory=directory)
        self.shared = SharedData(len(self.team), self.cancelled)

    def _create_config(self) -> MaxLairConfig:
        return MaxLairConfig()
