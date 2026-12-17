"""OutbreakScript：大量出现刷闪怎么运行。"""

import logging
from collections.abc import Callable

from control_switch.clients import Device
from control_switch.games.script import Script

from .flows import Check, Initialize, Sandwich
from .session import OutbreakSession


class OutbreakScript(Script[OutbreakSession]):
    """把一个大量出现改成要刷的种类、挪到指定的地方，吃三明治、反复存档读身边的宝可梦找闪光。

    要读内存。每台机器从 initialize 开始，每一步返回下一步的名字，返回 None 就是跑完了；返回的步骤不存在时报错。
    """

    NAME = "sv_outbreak"
    REQUIRES = (True, True, True)

    @classmethod
    def session_class(cls) -> type[OutbreakSession]:
        return OutbreakSession

    def run_machine(self, device: Device) -> None:
        # 步骤名 → 跑这一步，返回下一步的名字，跑完了返回 None
        steps: dict[str, Callable[[], str | None]] = {
            "initialize": lambda: Initialize(self.sw, device).run(),
            "sandwich": lambda: Sandwich(self.sw, device).run(),
            "check": lambda: Check(self.sw, device).run(),
        }
        step: str | None = self.FIRST_STEP
        while step is not None:
            if step not in steps:
                raise LookupError(f"没有 {step} 这一步")
            logging.info(f"开始 {step}")
            step = steps[step]()
        logging.info("跑完了")
