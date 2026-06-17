"""画面レイアウトの構築。"""

import dash_bootstrap_components as dbc
from dash import dcc, html

from .config import (
    CMD_STYLE,
    DEFAULT_MAX_CASES,
    DEFAULT_TIMEOUT_MS,
    DEFAULT_WORKERS,
)
from .presets import create_editor

# エディタの初期コード。
DEFAULT_GEN_CODE = "import random\nprint(random.randint(1, 100))\n"
DEFAULT_CPP_CODE = (
    "#include <iostream>\n"
    "using namespace std;\n"
    "int main() {\n"
    "  int n; cin >> n;\n"
    "  cout << n << endl;\n"
    "  return 0;\n"
    "}\n"
)

# 言語選択ラジオの選択肢。
LANG_OPTIONS = [
    {"label": "Python", "value": "python"},
    {"label": "C++", "value": "c_cpp"},
]


def _settings_panel():
    """最大テスト数やタイムアウトなどの設定パネルを作る。"""
    controls = [
        dbc.Col(
            [
                html.Label("最大テスト数"),
                dbc.Input(
                    id="max-cases", type="number", value=DEFAULT_MAX_CASES, min=1
                ),
            ],
            width=2,
        ),
        dbc.Col(
            [
                html.Label("タイムアウト(ms)"),
                dbc.Input(
                    id="timeout-ms",
                    type="number",
                    value=DEFAULT_TIMEOUT_MS,
                    min=100,
                    step=100,
                ),
            ],
            width=2,
        ),
        dbc.Col(
            [
                html.Label("並列数"),
                dbc.Input(
                    id="parallel-count",
                    type="number",
                    value=DEFAULT_WORKERS,
                    min=1,
                    step=1,
                ),
            ],
            width=2,
        ),
        dbc.Col(
            [
                html.Label("エラー判定", style={"display": "block"}),
                dbc.Switch(
                    id="continue-on-error",
                    label="エラー時も続行",
                    value=False,
                ),
            ],
            width=2,
        ),
        dbc.Col(
            [
                html.Label("実行順", style={"display": "block"}),
                dbc.Switch(
                    id="run-unordered",
                    label="順不同で実行",
                    value=False,
                ),
            ],
            width=2,
        ),
        dbc.Col(
            [
                html.Label(""),
                dbc.Button(
                    "入力のみ生成",
                    id="gen-only-button",
                    color="info",
                    className="w-100 d-block",
                ),
            ],
            width=2,
        ),
    ]
    return dbc.Row(
        [
            dbc.Col(
                [
                    dbc.Card(
                        [dbc.CardBody([dbc.Row(controls)], className="p-3")],
                        className="mb-3",
                    )
                ],
                width=10,
            )
        ],
        justify="center",
    )


def _run_buttons():
    """テスト実行と停止のボタン列を作る。"""
    return dbc.Row(
        [
            dbc.Col(
                dbc.Button(
                    "新たなテスト実行",
                    id="run-new-button",
                    color="success",
                    size="lg",
                    className="w-100",
                ),
                width=4,
            ),
            dbc.Col(
                dbc.Button(
                    "前と同じ入力で実行",
                    id="run-prev-button",
                    color="secondary",
                    size="lg",
                    className="w-100",
                ),
                width=4,
            ),
            dbc.Col(
                dbc.Button(
                    "停止",
                    id="stop-button",
                    color="danger",
                    size="lg",
                    className="w-100",
                ),
                width=2,
            ),
        ],
        justify="center",
        className="mb-4",
    )


def _code_panel(
    title,
    prefix,
    default_lang,
    compile_placeholder,
    compile_default,
    run_default,
    code_default,
    code_mode,
):
    """1 つのコード入力パネル (見出し、言語選択、コマンド、エディタ) を作る。

    各要素の id は ``prefix`` から導出する。例: ``prefix="gen"`` なら
    ``gen-lang`` ``gen-compile-cmd`` ``gen-run-cmd`` ``gen-code``。
    """
    return dbc.Col(
        [
            html.Div(
                [
                    html.H4(
                        title,
                        style={"display": "inline-block", "marginRight": "15px"},
                    ),
                    dbc.RadioItems(
                        id=f"{prefix}-lang",
                        options=LANG_OPTIONS,
                        value=default_lang,
                        inline=True,
                        style={"display": "inline-block"},
                    ),
                ]
            ),
            dbc.Input(
                id=f"{prefix}-compile-cmd",
                placeholder=compile_placeholder,
                value=compile_default,
                style=CMD_STYLE,
                className="mb-1",
            ),
            dbc.Input(
                id=f"{prefix}-run-cmd",
                placeholder="実行コマンド",
                value=run_default,
                style=CMD_STYLE,
                className="mb-2",
            ),
            create_editor(f"{prefix}-code", code_mode, code_default),
        ],
        width=4,
    )


def _code_panels():
    """Generator / Correct / Trial の 3 パネルを横並びで作る。"""
    return dbc.Row(
        [
            _code_panel(
                "Generator",
                "gen",
                "python",
                "コンパイル(不要なら空欄)",
                "",
                "python3 gen.py",
                DEFAULT_GEN_CODE,
                "python",
            ),
            _code_panel(
                "Correct",
                "correct",
                "c_cpp",
                "コンパイルコマンド",
                "g++ -O3 correct.cpp -o correct",
                "./correct",
                DEFAULT_CPP_CODE,
                "c_cpp",
            ),
            _code_panel(
                "Trial",
                "target",
                "c_cpp",
                "コンパイルコマンド",
                "g++ -O3 target.cpp -o target",
                "./target",
                DEFAULT_CPP_CODE,
                "c_cpp",
            ),
        ]
    )


def build_layout():
    """アプリ全体のレイアウトを構築する。"""
    return dbc.Container(
        [
            html.H2(
                "Competitive Programming Random Test Checker",
                className="mt-4 mb-3 text-center",
            ),
            _settings_panel(),
            html.Div(id="gen-only-result", className="mb-3"),
            _run_buttons(),
            _code_panels(),
            # アイドル時は止めておき、実行中だけ動かす (start_tests / update_header が制御)。
            dcc.Interval(
                id="progress-interval", interval=500, n_intervals=0, disabled=True
            ),
            # 結果一覧を再描画した時点の結果総数。増えたときだけ一覧を作り直す。
            dcc.Store(id="results-counter", data=-1),
            html.Div(
                [
                    # ヘッダ (ステータス・進捗バー・まとめ) は毎回更新する軽い領域。
                    html.Div(id="progress-header"),
                    # 結果一覧は件数が増えたときだけ更新する重い領域。
                    html.Div(id="progress-results"),
                ],
                className="mt-4 mb-5",
            ),
            html.Div(id="dummy-stop", style={"display": "none"}),
        ],
        fluid=True,
    )
