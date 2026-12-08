"""所有游戏共用的配置：路径、等画面和摇杆的计时，以及 .env 里的服务地址。每个脚本的配置继承 BaseConfig。

只放几处都用、或者每个脚本可能要改的值；只有一处用的固定值写在用它的那个文件里。
"""

import os
from functools import cache
from pathlib import Path

from dotenv import load_dotenv


class BaseConfig:
    """和游戏无关的配置。"""

    # ---- 路径 ----
    # 仓库根目录
    root = Path(__file__).resolve().parents[2]
    # 这个脚本的日志和出错时的截图，每个脚本覆盖成自己的目录
    log_dir = root / "runs" / "logs"

    # ---- 等画面 ----
    # 等画面出现、一直按到画面出现，最多等几秒
    wait_timeout = 60.0
    # 两次截图之间等几秒：采集卡一秒能截几十帧，不等会一帧接一帧地识别，白占 CPU
    capture_interval = 0.2
    # press_until、press_until_changed 按一下之后最多看几秒画面，没变就再按
    press_interval = 0.3

    # ---- 摇杆 ----
    # 推一下摇杆保持多久，光标正好移一格
    stick_tick = 0.08

    def __init__(self) -> None:
        # ---- .env 里的服务地址 ----
        # 不写是 None：PKHeX 服务用 Pkhex 自己的默认地址，Discord 不发通知
        self._load_env()
        self.pkhex_api_url = os.environ.get("PKHEX_API_URL") or None
        self.discord_webhook_url = os.environ.get("DISCORD_WEBHOOK_URL") or None

    @property
    def failed_dir(self) -> Path:
        """出错时存下的这一局的截图，清空日志时不删。"""
        return self.log_dir / "failed"

    @staticmethod
    @cache
    def _load_env() -> None:
        """读根目录的 .env，整个程序只读一次。已经有的环境变量不覆盖（测试先读了 .env.test）。"""
        load_dotenv()
