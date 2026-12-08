"""剑盾的脚本共用的 Session：config 是 SwshConfig。每个脚本的 Session 继承它。"""

from control_switch.games.swsh.config import SwshConfig
from control_switch.session import Session


class SwshSession(Session):
    """剑盾的 Session，sw.config 是 SwshConfig。"""

    config: SwshConfig
    CONFIG = SwshConfig
