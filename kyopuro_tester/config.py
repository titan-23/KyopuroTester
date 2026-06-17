"""パス、スタイル、既定値などの定数。"""

import os

TESTER_DIR = "./tester"
INPUTS_DIR = os.path.join(TESTER_DIR, "inputs")
HISTORY_DIR = os.path.join(TESTER_DIR, "history")

# 結果一覧に保持する最大件数。
MAX_RESULTS = 100

# 設定パネルの初期値。
DEFAULT_MAX_CASES = 100
DEFAULT_TIMEOUT_MS = 2000

# 並列数の初期値。入力生成と (順不同時の) テスト実行に使う。
DEFAULT_WORKERS = min(4, os.cpu_count() or 1)

# 入力のみ生成するときの実行タイムアウト(秒)。
GEN_ONLY_TIMEOUT_SEC = 5

# コンパイルのタイムアウト(秒)。固まったコンパイルを打ち切る。
COMPILE_TIMEOUT_SEC = 30

# 履歴 (history/<timestamp>) を残す最大数。古いものから削除する。
HISTORY_KEEP = 50

# コマンド入力欄の見た目。
CMD_STYLE = {
    "fontFamily": "monospace",
    "backgroundColor": "#1e1e1e",
    "color": "#d4d4d4",
    "border": "1px solid #444",
    "fontSize": "14px",
}


def ensure_dirs():
    """実行時データ用のディレクトリを作成する。"""
    os.makedirs(INPUTS_DIR, exist_ok=True)
    os.makedirs(HISTORY_DIR, exist_ok=True)
