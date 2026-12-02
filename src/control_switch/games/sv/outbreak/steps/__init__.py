"""大量出现刷闪的步骤。

人在要刷的那张地图的野外。先重启一次游戏，在标题画面改种类、位置和击败数；然后做一个带闪耀力的三明治；
接着一直循环：打开主菜单存档，读内存里身边的宝可梦，没有闪光就开野餐再收起刷新；
有闪光就推送，重启游戏把人放到它旁边，丢球抓住，改球，存档，回到开头重新设位置、做三明治接着刷。
三明治快过期了重新做。
"""

from .capture import capture
from .initialize import initialize
from .sandwich import sandwich
from .scan import scan

__all__ = [
    "capture",
    "initialize",
    "sandwich",
    "scan",
]
