"""IncubatorSession：孵蛋刷闪这次运行的状态。"""

from control_switch.session import Session

from .clients import IncubatorRunFile
from .config import IncubatorConfig


class IncubatorSession(Session[IncubatorConfig, IncubatorRunFile]):
    """孵蛋刷闪这次运行的状态。每台机器孵到哪里了记在各自的 IncubatorSwitch 上。"""

    def _create_config(self) -> IncubatorConfig:
        return IncubatorConfig()

    @classmethod
    def run_file_class(cls) -> type[IncubatorRunFile]:
        return IncubatorRunFile
