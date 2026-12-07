"""在 Mac 上开一个窗口，实时显示采集卡的画面。在窗口里按 q 关掉。

用法：python scripts/view_capture.py 机器，机器是 src/control_switch/switches.toml 里 [switch.名字] 的名字，
用这台机器配置的采集卡。和脚本同时读同一张采集卡没问题，
macOS 允许几个程序一起读同一个摄像头。读不到画面（Switch 休眠、采集卡拔了）时隔一秒重新打开。
"""

import sys
import time

import cv2

from control_switch.device import DeviceCheckError, SwitchesError, open_capture_card_for

# 窗口里显示的大小
WIDTH, HEIGHT = 1280, 720


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(
            "用法：make view switch=机器，机器是 src/control_switch/switches.toml 里 [switch.名字] 的名字"
        )
    while True:
        try:
            card = open_capture_card_for(sys.argv[1])
        except SwitchesError as error:
            sys.exit(str(error))
        except DeviceCheckError as error:
            print(f"{error}，1 秒后重新打开")
            time.sleep(1)
            continue
        try:
            while True:
                cv2.imshow("Switch", cv2.resize(card.pixel_peek(), (WIDTH, HEIGHT)))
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
