"""朱紫的脚本共用的 Session：config 是 SwshConfig。每个脚本的 Session 继承它。"""

from control_switch.clients import Log
from control_switch.device import Devices
from control_switch.games.swsh.config import SwshConfig
from control_switch.games.swsh.session import SwshSession


class MacLairSession(SwshSession):
    """朱紫的 Session，sw.config 是 SwshConfig。"""

    def __init__(self, config: SwshConfig, switch: str, devices: Devices, log: Log):
        super().__init__(config, switch, devices, log)
        self.config = config
