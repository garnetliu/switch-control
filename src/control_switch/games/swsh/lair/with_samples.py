"""极巨大冒险刷闪，带采样本：步骤和 swsh/lair 一样，只是 session 里放的是 SampleCollector。"""

from control_switch.device import Devices
from control_switch.settings import Settings

from . import REQUIRES, START, STEPS, TITLE_IDS
from .sample_collector import SampleCollector
from .session import LairSession


class SamplingLairSession(LairSession):
    """把采样本接口换成 SampleCollector 的 LairSession。"""

    def __init__(self, settings: Settings, devices: Devices):
        super().__init__(settings, devices)
        self.samples = SampleCollector()


SESSION = SamplingLairSession

__all__ = ["REQUIRES", "SESSION", "START", "STEPS", "TITLE_IDS"]
