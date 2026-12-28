"""每个游戏、每个脚本自己的东西，和每个脚本怎么运行的基类 Script。

一个脚本一个目录，里面按顶层同样的规则分层，最上面是 script.py。
"""

from .restart_game import RestartGameScript
from .script import Script
from .sv.incubator import IncubatorScript
from .sv.outbreak import OutbreakScript
from .swsh.max_lair import MaxLairScript
from .swsh.regi import RegiScript

__all__ = [
    "IncubatorScript",
    "MaxLairScript",
    "OutbreakScript",
    "RegiScript",
    "RestartGameScript",
    "Script",
]
