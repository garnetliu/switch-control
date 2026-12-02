"""大量出现刷闪用的 Session：带着存档块的读写和刷的过程中的状态。"""

from control_switch.clients import Pkhex
from control_switch.device import Devices
from control_switch.games.sv.outbreak.blocks import SaveBlocks
from control_switch.games.sv.session import SvSession
from control_switch.settings import Settings

from .config import OutbreakConfig
from .types import Pokemon


class OutbreakSession(SvSession):
    """步骤里用 sw.config、sw.blocks 取。"""

    config: OutbreakConfig

    def __init__(self, settings: Settings, devices: Devices):
        super().__init__(OutbreakConfig(), settings, devices)
        self.pkhex = Pkhex(settings.pkhex_api_url)
        self.blocks = SaveBlocks(self.memory, self.pkhex, self.config.block_key_pointer)
        # 上一个三明治是什么时候吃的（time.monotonic()），还没吃过是 None
        self.sandwich_at: float | None = None
        # 刷了几轮，写日志用
        self.rounds = 0
        # 要抓的那只闪光：scan 读到的那一只，还没刷到是 None
        self.target: Pokemon | None = None
