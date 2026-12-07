"""极巨大冒险刷闪，带采样本：步骤和 swsh/lair 一样，只是 session 里放的是 SampleCollector。"""

from control_switch.clients import Log
from control_switch.device import Devices

from . import REQUIRES, STEPS, TITLE_IDS
from .sample_collector import SampleCollector
from .session import LairSession


class SamplingLairSession(LairSession):
    """把采样本接口换成 SampleCollector 的 LairSession。"""

    def __init__(self, switch: str, devices: Devices, log: Log):
        super().__init__(switch, devices, log)
        self.samples = SampleCollector()


SESSION = SamplingLairSession

__all__ = ["REQUIRES", "SESSION", "STEPS", "TITLE_IDS"]
