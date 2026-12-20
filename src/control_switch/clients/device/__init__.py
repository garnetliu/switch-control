"""一台机器的设备：取图、按键、读写内存，各有几种实现。"""

from .botbase import Botbase
from .capture_card import CaptureCard
from .device import Device
from .interfaces import Controller, ImageSource, Memory
from .serial_pad import SerialPad
from .switch import Switch

__all__ = [
    "Botbase",
    "CaptureCard",
    "Controller",
    "Device",
    "ImageSource",
    "Memory",
    "SerialPad",
    "Switch",
]
