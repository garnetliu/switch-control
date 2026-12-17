"""Flow：流程类的基类。"""

from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from control_switch.clients import Device
from control_switch.config import BaseConfig
from control_switch.session import Session

# 流程用的 Session：共用的流程用 Session[BaseConfig]，脚本自己的流程用这个脚本的 Session
SessionT = TypeVar("SessionT", bound=Session[BaseConfig])
# run() 的返回值：大多数流程没有，是 None；脚本的一步返回下一步的名字
T = TypeVar("T")


class Flow(ABC, Generic[SessionT, T]):
    """一个跨画面的流程：构造时收 (sw, device)，run() 执行。

    超时、按键间隔这类参数写成子类的类属性，要换值就在子类里覆盖。
    """

    def __init__(self, sw: SessionT, device: Device) -> None:
        self._sw = sw
        self._device = device

    @abstractmethod
    def run(self) -> T:
        """执行这个流程。"""
