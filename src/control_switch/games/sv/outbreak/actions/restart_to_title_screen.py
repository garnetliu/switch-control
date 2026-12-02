"""重启游戏停在标题画面，重新找存档块。"""

import time

from control_switch.actions import restart_to_title

from ..session import OutbreakSession


def restart_to_title_screen(sw: OutbreakSession) -> None:
    """关掉游戏重开，停在标题画面，等存档读进内存（title_wait 秒）之后重新找存档块表。

    重启之后存档块的地址会变。停在标题画面时改内存里的存档块，游戏进游戏时才会用。
    """
    restart_to_title(sw)
    time.sleep(sw.config.title_wait)
    sw.blocks.locate()
