"""Flow：流程类的基类。"""

from abc import ABC, abstractmethod

from control_switch.clients import Device
from control_switch.session import Session


class Flow(ABC):
    """一个跨画面的流程：构造时收 (sw, device)，run() 执行。

    超时、按键间隔这类参数写成子类的类属性，要换值就在子类里覆盖。
    """

    def __init__(self, sw: Session, device: Device) -> None:
        self._sw = sw
        self._device = device

    @abstractmethod
    def run(self) -> None:
        """执行这个流程。"""
