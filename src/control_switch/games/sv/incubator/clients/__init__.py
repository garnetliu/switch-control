"""孵蛋刷闪用到的外部东西：带着每台机器孵到哪里了的 Switch，和这个脚本自己的错误类型。"""

from .errors import BasketNotFoundError
from .switch import IncubatorSwitch

__all__ = ["BasketNotFoundError", "IncubatorSwitch"]
