"""在 Mac 上开一个窗口，实时显示采集卡的画面。在窗口里按 q 关掉。

用法：python scripts/view_capture.py 机器，机器是 switches.toml 里 [switch.名字] 的名字，
用这台机器配置的采集卡（capture_device）。只打开采集卡，不拿这台机器的锁，不连按键。
和脚本同时读同一张采集卡没问题，macOS 允许几个程序一起读同一个摄像头。
读不到画面（Switch 休眠、采集卡拔了）时隔一秒重新打开。
"""

import sys
import time
import tomllib

import cv2

from control_switch.clients import CaptureCard, DeviceOpenError
from control_switch.config import SWITCHES_FILE

# 窗口里显示的大小
WIDTH, HEIGHT = 1280, 720


def capture_device(name: str) -> int:
    """switches.toml 里这台机器的采集卡序号。没有这台机器、它不是用采集卡取图的，打印报错退出。"""
    switches = tomllib.loads(SWITCHES_FILE.read_text(encoding="utf-8")).get("switch", {})
    if name not in switches:
        sys.exit(f"{SWITCHES_FILE} 里没有 [switch.{name}]，有：{'、'.join(switches)}")
    table = switches[name]
    if table.get("screen") != "capture":
        sys.exit(
            f"[switch.{name}] 不是用采集卡取图的（screen = {table.get('screen')!r}），没有画面可以看"
        )
    return table.get("capture_device", 0)


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("用法：make view switch=机器，机器是 switches.toml 里 [switch.名字] 的名字")
    index = capture_device(sys.argv[1])
    while True:
        try:
            card = CaptureCard.open(index)
        except DeviceOpenError as error:
            print(f"{error}，1 秒后重新打开")
            time.sleep(1)
            continue
        try:
            while True:
                cv2.imshow("Switch", cv2.resize(card.grab(), (WIDTH, HEIGHT)))
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    cv2.destroyAllWindows()
                    return
        except ConnectionError:
            # 采集卡读不到画面（Switch 休眠、采集卡拔了），关掉重新打开
            time.sleep(1)
        finally:
            card.close()


if __name__ == "__main__":
    main()
