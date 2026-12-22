"""Dialog：画面下方的对话框。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class Dialog(Screen):
    """画面下方有对话框：左上角是黄色的小角标，框里大部分是暗色。"""

    description = "对话框"
    # 左上角的黄色小角标，黄色占比超过 CORNER_MIN
    CORNER: Rect = ((0.251, 0.724), (0.271, 0.741))
    CORNER_MIN = 0.3
    # 框里的暗色底（亮度小于 60）占比超过 BODY_MIN。左边从文字左边缘之前开始，
    # 右边停在右下角翻页的小三角之前，左右离暗色底的边缘一样远（1080p 下暗色底 0.255 到 0.744）
    BODY: Rect = ((0.279, 0.75), (0.721, 0.88))
    BODY_MIN = 0.8
    # 对话的第一行、第二行，读字用
    FIRST_LINE: Rect = ((0.28, 0.75), (0.573, 0.81))
    SECOND_LINE: Rect = ((0.28, 0.81), (0.573, 0.88))

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            screenshot.color_ratio(self.CORNER, (20, 150, 180), (35, 255, 255), label="对话框角标")
            > self.CORNER_MIN
            and screenshot.color_ratio(self.BODY, (0, 0, 0), (180, 255, 59), label="对话框暗底")
            > self.BODY_MIN
        )

    def _says(self, screenshot: Screenshot, line: Rect, texts: tuple[str, ...]) -> bool:
        """对话框的 line 这一行读出来对得上 texts 里的一个。"""
        text = screenshot.read_text(line, label=f"{self.description}的字")
        return self._match_text(text, texts) is not None
