"""Switch 系统画面的判断：HOME 菜单、关闭软件的确认框、选用户的界面、开机后的彩色画面。

和游戏无关，只看一张截图。区域是比例坐标，720p 和 1080p 通用。
"""

from control_switch.types import Rect

from .image import ImageChecker

# HOME 菜单底部「切换用户」的提示。actions/check_buttons.py 也盯这一块看按 HOME 生效没有
HOME_HINT: Rect = ((0.5, 0.9), (1.0, 1.0))


def home_shown(screen: ImageChecker) -> bool:
    """HOME 菜单：游戏图标下面有「切换用户」的提示。"""
    return screen.has_text(HOME_HINT, "切换用户", label="HOME 菜单")


def close_dialog_shown(screen: ImageChecker) -> bool:
    """HOME 菜单上按 Y 切换用户时，问要不要先关闭软件的确认框。"""
    # 确认框里的文字
    dialog: Rect = ((0.45, 0.38), (0.8, 0.5))
    return screen.has_text(dialog, "将关闭软件", label="关闭软件的确认框")


def user_picker_shown(screen: ImageChecker) -> bool:
    """选用户的界面：标题是「由谁来游玩软件」。"""
    # 界面的标题
    title: Rect = ((0.0, 0.45), (0.5, 0.55))
    return screen.has_text(title, "由谁来游玩软件", label="选用户的界面")


def colorful(screen: ImageChecker) -> bool:
    """画面是彩色的：鲜艳的像素（饱和度、亮度都不低）至少占 30%。

    实测占比：开机 logo 和黑屏 0，选用户的界面 0.08，HOME 0.21，开场动画、标题画面和游戏里都在 0.32 以上。
    """
    min_ratio = 0.3
    ratio = screen.color_ratio(
        ((0, 0), (1, 1)), (0, 100, 60), (180, 255, 255), label="开场的彩色画面"
    )
    return ratio >= min_ratio
