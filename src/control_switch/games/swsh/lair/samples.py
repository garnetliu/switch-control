"""采样本的接口和空实现：流程（readers、steps）只依赖这里的 Samples，不知道样本怎么存。

Session 里平时放 NoSamples（什么都不做）；带采样本启动时换成 sample_collector.SampleCollector。
这个模块不导入 session，session 才能用 NoSamples 当默认值。
"""

from typing import TYPE_CHECKING, Protocol

from control_switch.verify import ImageChecker

if TYPE_CHECKING:
    from .session import LairSession
    from .team_status import TeamStatus


class Samples(Protocol):
    """流程在要看画面的那几个时刻调的接口。"""

    def note_ore(self, sw: "LairSession", image: ImageChecker) -> None:
        """和科学家对话时每看到一张截图调一次，记下显示着极矿石数量的那一张。"""
        ...

    def rentals(self, sw: "LairSession", name_ids: list[str]) -> None:
        """选宝可梦界面，内存读到三只租借宝可梦之后调。"""
        ...

    def battle_team(self, sw: "LairSession", status: "TeamStatus") -> None:
        """战斗里内存读到队伍之后调。"""
        ...

    def battle_opponent(self, sw: "LairSession", name_id: str) -> None:
        """战斗里内存读到对手之后调。"""
        ...

    def ore(self, sw: "LairSession", count: int) -> None:
        """内存读到极矿石数量之后调。"""
        ...

    def route_frame(self, sw: "LairSession", image: ImageChecker) -> None:
        """开场镜头往上移动、等路线图出现的过程中，每截到一帧调一次（读路线图要的连续画面）。"""
        ...

    def route_scan_done(self, sw: "LairSession") -> None:
        """路线图出现、不再截帧之后调一次。"""
        ...


class NoSamples:
    """什么都不做：不按键、不写文件。"""

    def note_ore(self, sw: "LairSession", image: ImageChecker) -> None:
        pass

    def rentals(self, sw: "LairSession", name_ids: list[str]) -> None:
        pass

    def battle_team(self, sw: "LairSession", status: "TeamStatus") -> None:
        pass

    def battle_opponent(self, sw: "LairSession", name_id: str) -> None:
        pass

    def ore(self, sw: "LairSession", count: int) -> None:
        pass

    def route_frame(self, sw: "LairSession", image: ImageChecker) -> None:
        pass

    def route_scan_done(self, sw: "LairSession") -> None:
        pass
