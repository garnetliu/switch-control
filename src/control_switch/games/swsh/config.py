"""剑盾的脚本共用的配置：几个地方都用到的值才放这里，只有一处用的写在那个文件里。"""

from importlib.resources import files
from pathlib import Path

from control_switch.config import BaseConfig


class SwshConfig(BaseConfig):
    """剑盾的配置。"""

    # 数据文件和图片资源
    data_dir = Path(str(files("control_switch.games.swsh") / "data"))
    # 游戏的语言，对应数据文件里 names 的键
    language = "zh-Hans"
