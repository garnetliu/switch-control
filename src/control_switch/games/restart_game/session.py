"""RestartGameSession：重启游戏这次运行的状态。"""

from control_switch.clients import RunFile
from control_switch.session import Session

from .config import RestartGameConfig


class RestartGameSession(Session[RestartGameConfig, RunFile]):
    """重启游戏这次运行的状态。main.toml 里只有 script 和 team。"""

    def _create_config(self) -> RestartGameConfig:
        return RestartGameConfig()

    @classmethod
    def run_file_class(cls) -> type[RunFile]:
        return RunFile
