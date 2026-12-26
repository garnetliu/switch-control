"""ConnectInternet：用互联网组队时连接互联网。"""

import logging

from control_switch.clients import FlowError
from control_switch.flows import Flow

from ..clients import MaxLairSwitch
from ..screens import InternetConnecting, InternetMenu, InternetMenuGone
from ..session import MaxLairSession


class ConnectInternet(Flow[MaxLairSession, MaxLairSwitch, None]):
    """用互联网组队时才连接，本地连接的什么都不做。能读内存的机器（破解的）不能联网，抛 FlowError。

    从研究员面前开始：按 Y 打开 Y 通信，还是本地连接的按 + 连接互联网，一直按 B 退出来。
    只管按键，不检查连上了没有：没开通 Nintendo Switch Online 的会弹出提示，也按 B 关掉。
    """

    def run(self) -> None:
        if self._sw.run_file.connection != "online":
            return
        if self._switch.memory is not None:
            raise FlowError(f"{self._switch.name} 是破解的，不能连接互联网", self._grab())
        click = self._switch.controller.click
        internet_menu = self.press_until(lambda: click("Y", 0), InternetMenu())
        if internet_menu.is_local():
            self.press_until(lambda: click("PLUS", 0), InternetConnecting())
        # 正在连接时按 B 没有反应，连完了才退得出来
        self.press_until(lambda: click("B", 0), InternetMenuGone())
        logging.info("按过连接互联网了，没有检查连上了没有")
