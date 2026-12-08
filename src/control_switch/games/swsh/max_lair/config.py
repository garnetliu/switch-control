"""孵蛋刷闪的配置：玩法、走路路线、坐标、颜色阈值、等待时间。

坐标是占画面宽高的比例，720p（botbase）和 1080p（采集卡）通用；
照 PokemonAutomation（Arduino-Source）的 PokemonSV 孵蛋流程，真机上和上游不同的在 README 里写明。
几个脚本共用的画面判断（对话框、野外、野餐、主菜单）的配置在 SvConfig。
"""

from control_switch.games.swsh.config import SwshConfig


class MacLairConfig(SwshConfig):
    """大冒险"""
