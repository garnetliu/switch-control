"""Switch：一台机器。"""

from .device import Device


class Switch(Device):
    """一台机器：它的设备，加上脚本运行时这台机器的数据；脚本有自己的数据时继承它。"""
