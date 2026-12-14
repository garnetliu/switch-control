"""每个游戏、每个脚本自己的东西。一个脚本一个目录，里面按顶层同样的规则分层。"""

from .restart_game import RestartGameSession

__all__ = ["RestartGameSession"]
