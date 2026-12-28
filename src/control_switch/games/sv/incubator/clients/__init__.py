"""孵蛋刷闪用到的外部东西：main.toml、带着每台机器孵到哪里了的 Switch。"""

from .run_file import IncubatorRunFile
from .switch import IncubatorSwitch

__all__ = ["IncubatorRunFile", "IncubatorSwitch"]
