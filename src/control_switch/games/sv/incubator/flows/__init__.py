"""孵蛋刷闪的流程，一个文件一个类。每一步一个类，run() 返回下一步的名字。"""

from .fetch import Fetch
from .hatch import Hatch
from .initialize import Initialize
from .release import Release

__all__ = ["Fetch", "Hatch", "Initialize", "Release"]
