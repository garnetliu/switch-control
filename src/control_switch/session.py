"""一次运行的状态：配置、当前步骤、这一局的截图、通知，以及取图、按键、读写内存的设备。"""

from collections.abc import Sequence
from typing import ClassVar, NamedTuple

from control_switch.clients import Log, Notifier
from control_switch.config import BaseConfig
from control_switch.device import Devices, Memory, close_devices
from control_switch.types import Mark, Picture


class Frame(NamedTuple):
    """记在内存里的一张截图。"""

    # 截图的时间（time.time()）
    time: float
    # 截图时在哪一步、在看什么
    step: str
    what: str
    # 截图：JPEG 字节（采集卡的 BGR 数组在 capture 里压成 JPEG 再记）
    data: Picture
    # 在这张图上检查过的区域和检查的说明（和 ImageChecker.marks 是同一个列表，检查时往里加），存图时画出来
    marks: Sequence[Mark] = ()


class Session:
    """步骤里用 sw 取：sw.config、sw.controller.click(...)、sw.screen.pixel_peek()、sw.memory.peek(...)。"""

    # 每个脚本都从这一步开始跑，脚本的 STEPS 里必须有它
    FIRST_STEP = "initialize"
    # 这个 Session 用的配置类：入口创建 Session 之前要用它的 log_dir 先开日志，子类改成自己的配置
    CONFIG: ClassVar[type[BaseConfig]] = BaseConfig

    def __init__(
        self,
        config: BaseConfig,
        switch: str,
        devices: Devices,
        log: Log,
        notifier: Notifier | None = None,
    ):
        """log 是入口一开始就建好、已经开始写的这次运行的日志。notifier 不给时按 config 里的 Discord 地址建一个。"""
        self.config = config
        # 这台机器在 src/control_switch/switches.toml 里的名字，日志目录和通知里用来区分是哪台
        self.switch = switch
        # 现在是哪一步：从 FIRST_STEP 开始，入口的循环每一步之前写进来
        self.step = self.FIRST_STEP
        # 这一局截过的图，只放在内存里；出错时入口才把它们写进日志目录，新的一局开始时清空
        self.frames: list[Frame] = []
        # 这次运行的日志：入口建好传进来，每一轮开始时步骤里调 sw.log.new_round()
        self.log = log
        # 往 Discord 推送消息，步骤里用 sw.notifier 取
        self.notifier = notifier or Notifier(webhook_url=config.discord_webhook_url, name=switch)
        self.screen = devices.screen
        self.controller = devices.controller
        self._memory = devices.memory

    @property
    def memory(self) -> Memory:
        """读写内存的设备。这台机器没有时抛 RuntimeError。

        脚本在 REQUIRES 里写了 memory 的，入口启动时已经检查过这台机器有；走到这里说明脚本要读内存却没写。
        """
        if self._memory is None:
            raise RuntimeError(
                "这台机器没有读内存的设备，用到内存的脚本要在 REQUIRES 里写上 memory"
            )
        return self._memory

    @property
    def has_memory(self) -> bool:
        """这台机器配了读内存的设备吗。破解和没破解做法不一样的地方看它。"""
        return self._memory is not None

    def close(self) -> None:
        """关闭设备：同一个对象只关一次，没有的跳过。"""
        close_devices(Devices(self.screen, self.controller, self._memory))
