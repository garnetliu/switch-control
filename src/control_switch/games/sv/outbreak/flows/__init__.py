"""大量出现刷闪的流程，一个文件一个类。每一步一个类，run() 返回下一步的名字。"""

from .check import Check
from .initialize import Initialize
from .sandwich import Sandwich

__all__ = ["Check", "Initialize", "Sandwich"]
