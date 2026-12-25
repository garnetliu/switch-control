"""OutbreakSession：大量出现刷闪这个脚本的一次运行。"""

from pathlib import Path

from control_switch.clients import EnvError, Pkhex
from control_switch.session import Session

from .clients import OutbreakRunFile
from .config import OutbreakConfig


class OutbreakSession(Session[OutbreakConfig, OutbreakRunFile]):
    """大量出现刷闪这次运行的状态，多了一个 PKHeX。要刷的大量出现由人在开始之前走过去站好，这里不管。"""

    def __init__(self, *, directory: Path):
        super().__init__(directory=directory)
        if self.config.pkhex_api_url is None:
            raise EnvError(
                ".env 里要写 PKHEX_API_URL（PKHeX 服务的地址），例如 http://127.0.0.1:8787"
            )
        self.pkhex = Pkhex(self.config.pkhex_api_url)

    def _create_config(self) -> OutbreakConfig:
        return OutbreakConfig()

    @classmethod
    def run_file_class(cls) -> type[OutbreakRunFile]:
        return OutbreakRunFile
