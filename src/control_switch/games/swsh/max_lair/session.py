"""MaxLairSession：极巨大冒险这次运行的状态。"""

from pathlib import Path

from control_switch.clients import Discord
from control_switch.session import Session

from .clients import MaxLairRunFile, PokemonData
from .config import MaxLairConfig


class MaxLairSession(Session[MaxLairConfig, MaxLairRunFile]):
    """极巨大冒险这次运行的状态，多了一份宝可梦的数据。所有机器共用的数据在 run_file 里。"""

    def __init__(self, *, directory: Path):
        super().__init__(directory=directory)
        self.pokemon = PokemonData()
        # 发组队密码的 Discord 频道，和发战报的分开，不用排在战报后面等
        self.link_code_discord = Discord(self.config.link_code_webhook_url)

    def cancel(self, reason: str) -> None:
        """叫停所有机器，在等别的机器的也打断。"""
        super().cancel(reason)
        self.run_file.all_ready.abort()

    def _create_config(self) -> MaxLairConfig:
        return MaxLairConfig()

    @classmethod
    def run_file_class(cls) -> type[MaxLairRunFile]:
        return MaxLairRunFile
