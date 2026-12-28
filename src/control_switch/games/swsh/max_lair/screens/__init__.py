"""极巨大冒险的画面。区域是比例坐标，720p 和 1080p 通用。"""

from .action_chosen import ActionChosen
from .backpacker_menu import BackpackerMenu, BackpackerMenuGone
from .ball_menu import BallChanged, BallMenu, BallMenuGone
from .battle_menu import BattleMenu, BattleMenuTeam
from .boss_menu import BossMenu
from .catch_menu import CatchMenu
from .code_keypad import CodeKeypad, CodeKeypadSelected, CodeKeypadTyped
from .defeated import Defeated
from .dialog_battle import (
    DialogBattle,
    DialogBattleText,
    DialogFainted,
    DialogFaintedGone,
    DialogGas,
    DialogMoveBlocked,
    DialogTerrain,
    DialogWeather,
    DialogWin,
    PokemonAppeared,
)
from .dialog_berry import DialogBerry, DialogBerryGone
from .dialog_boss_found import DialogBossFound
from .dialog_scientist_gift import DialogScientistGift
from .dialog_scientist_no_swap import DialogScientistNoSwap
from .dialog_swap_none import DialogSwapNone
from .dialog_swap_taken import DialogSwapTaken
from .fork import Fork, ForkCursor, ForkCursorGone
from .internet_menu import InternetConnecting, InternetMenu, InternetMenuGone
from .leave_none_menu import LeaveNoneMenu
from .lobby import (
    LobbyCodeMenu,
    LobbyCodeSet,
    LobbyConnecting,
    LobbyGone,
    LobbyJoined,
    LobbyJoinedGone,
    LobbyReady,
    LobbyStart,
)
from .map import Map
from .move_menu import DynamaxSelected, MoveMenu
from .opponent_list import OpponentList
from .ore_count import OreCount
from .pokemon_options import PokemonOptions
from .researcher import Researcher
from .researcher_menu import ResearcherMenu
from .save_menu import SaveMenu
from .scientist_menu import ScientistMenu, ScientistMenuGone
from .select_pokemon_menu import SelectPokemonMenu, SelectPokemonMenuDrawn
from .starter_menu import StarterMenu, StarterSeed
from .summary import Summary, SummaryChanged, SummaryDrawn
from .swap_menu import SwapMenu
from .target_menu import TargetCursorMoved, TargetMenu

__all__ = [
    "ActionChosen",
    "BackpackerMenu",
    "BackpackerMenuGone",
    "BallChanged",
    "BallMenu",
    "BallMenuGone",
    "BattleMenu",
    "BattleMenuTeam",
    "BossMenu",
    "CatchMenu",
    "CodeKeypad",
    "CodeKeypadSelected",
    "CodeKeypadTyped",
    "Defeated",
    "DialogBattle",
    "DialogBattleText",
    "DialogBerry",
    "DialogBerryGone",
    "DialogBossFound",
    "DialogFainted",
    "DialogFaintedGone",
    "DialogGas",
    "DialogMoveBlocked",
    "DialogScientistGift",
    "DialogScientistNoSwap",
    "DialogSwapNone",
    "DialogSwapTaken",
    "DialogTerrain",
    "DialogWeather",
    "DialogWin",
    "DynamaxSelected",
    "Fork",
    "ForkCursor",
    "ForkCursorGone",
    "InternetConnecting",
    "InternetMenu",
    "InternetMenuGone",
    "LeaveNoneMenu",
    "LobbyCodeMenu",
    "LobbyCodeSet",
    "LobbyConnecting",
    "LobbyGone",
    "LobbyJoined",
    "LobbyJoinedGone",
    "LobbyReady",
    "LobbyStart",
    "Map",
    "MoveMenu",
    "OpponentList",
    "OreCount",
    "PokemonAppeared",
    "PokemonOptions",
    "Researcher",
    "ResearcherMenu",
    "SaveMenu",
    "ScientistMenu",
    "ScientistMenuGone",
    "SelectPokemonMenu",
    "SelectPokemonMenuDrawn",
    "StarterMenu",
    "StarterSeed",
    "Summary",
    "SummaryChanged",
    "SummaryDrawn",
    "SwapMenu",
    "TargetCursorMoved",
    "TargetMenu",
]
