"""画面下方的对话框和它的几种状态。"""

from .dialog import Dialog
from .dialog_gone import DialogGone
from .dialog_next_page import DialogNextPage
from .dialog_prompt import DialogPrompt

__all__ = ["Dialog", "DialogGone", "DialogNextPage", "DialogPrompt"]
