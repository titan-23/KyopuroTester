import dash
from dash import dcc, html, Input, Output, State, ctx
import dash_bootstrap_components as dbc
import dash_ace
import subprocess
import os
import hashlib
import datetime
import threading
import time

app = dash.Dash(__name__, external_stylesheets=[dbc.themes.DARKLY])

TESTER_DIR = "./tester"
os.makedirs(os.path.join(TESTER_DIR, "inputs"), exist_ok=True)
os.makedirs(os.path.join(TESTER_DIR, "history"), exist_ok=True)

APP_STATE = {
    "is_running": False,
    "stop_requested": False,
    "current_case": 0,
    "max_cases": 0,
    "case_results": [],  # passed_cases から変更し、すべての結果を保持
    "error_case": None,
    "message": "",
    "previous_inputs": [],
    "start_time": 0.0,
}

cmd_style = {
    "fontFamily": "monospace",
    "backgroundColor": "#1e1e1e",
    "color": "#d4d4d4",
    "border": "1px solid #444",
    "fontSize": "14px",
}


def create_editor(editor_id, mode, default_val):
    return dash_ace.DashAceEditor(
        id=editor_id,
        value=default_val,
        theme="monokai",
        mode=mode,
        tabSize=4,
        style={"height": "230px", "fontSize": "14px"},
        width="100%",
        className="mb-2",
    )


app.layout = dbc.Container(
    [
        html.H2(
            "Competitive Programming Random Test Checker",
            className="mt-4 mb-3 text-center",
        ),
        # 設定パネル
        dbc.Row(
            [
                dbc.Col(
                    [
                        dbc.Card(
                            [
                                dbc.CardBody(
                                    [
                                        dbc.Row(
                                            [
                                                dbc.Col(
                                                    [
                                                        html.Label("最大テスト数"),
                                                        dbc.Input(
                                                            id="max-cases",
                                                            type="number",
                                                            value=100,
                                                            min=1,
                                                        ),
                                                    ],
                                                    width=3,
                                                ),
                                                dbc.Col(
                                                    [
                                                        html.Label("タイムアウト(ms)"),
                                                        dbc.Input(
                                                            id="timeout-ms",
                                                            type="number",
                                                            value=2000,
                                                            min=100,
                                                            step=100,
                                                        ),
                                                    ],
                                                    width=3,
                                                ),
                                                dbc.Col(
                                                    [
                                                        html.Label(
                                                            "エラー判定",
                                                            style={"display": "block"},
                                                        ),
                                                        dbc.Switch(
                                                            id="continue-on-error",
                                                            label="エラー時も続行",
                                                            value=False,
                                                        ),
                                                    ],
                                                    width=3,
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
                                                    width=3,
                                                ),
                                            ]
                                        )
                                    ],
                                    className="p-3",
                                )
                            ],
                            className="mb-3",
                        )
                    ],
                    width=7,
                )
            ],
            justify="center",
        ),
        html.Div(id="gen-only-result", className="mb-3"),
        # 実行ボタン
        dbc.Row(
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
        ),
        # コード入力パネル
        dbc.Row(
            [
                dbc.Col(
                    [
                        html.Div(
                            [
                                html.H4(
                                    "Generator",
                                    style={
                                        "display": "inline-block",
                                        "marginRight": "15px",
                                    },
                                ),
                                dbc.RadioItems(
                                    id="gen-lang",
                                    options=[
                                        {"label": "Python", "value": "python"},
                                        {"label": "C++", "value": "c_cpp"},
                                    ],
                                    value="python",
                                    inline=True,
                                    style={"display": "inline-block"},
                                ),
                            ]
                        ),
                        dbc.Input(
                            id="gen-compile-cmd",
                            placeholder="コンパイル(不要なら空欄)",
                            value="",
                            style=cmd_style,
                            className="mb-1",
                        ),
                        dbc.Input(
                            id="gen-run-cmd",
                            placeholder="実行コマンド",
                            value="python3 gen.py",
                            style=cmd_style,
                            className="mb-2",
                        ),
                        create_editor(
                            "gen-code",
                            "python",
                            "import random\nprint(random.randint(1, 100))\n",
                        ),
                    ],
                    width=4,
                ),
                dbc.Col(
                    [
                        html.Div(
                            [
                                html.H4(
                                    "Correct",
                                    style={
                                        "display": "inline-block",
                                        "marginRight": "15px",
                                    },
                                ),
                                dbc.RadioItems(
                                    id="correct-lang",
                                    options=[
                                        {"label": "Python", "value": "python"},
                                        {"label": "C++", "value": "c_cpp"},
                                    ],
                                    value="c_cpp",
                                    inline=True,
                                    style={"display": "inline-block"},
                                ),
                            ]
                        ),
                        dbc.Input(
                            id="correct-compile-cmd",
                            placeholder="コンパイルコマンド",
                            value="g++ -O3 correct.cpp -o correct",
                            style=cmd_style,
                            className="mb-1",
                        ),
                        dbc.Input(
                            id="correct-run-cmd",
                            placeholder="実行コマンド",
                            value="./correct",
                            style=cmd_style,
                            className="mb-2",
                        ),
                        create_editor(
                            "correct-code",
                            "c_cpp",
                            "#include <iostream>\nusing namespace std;\nint main() {\n  int n; cin >> n;\n  cout << n << endl;\n  return 0;\n}\n",
                        ),
                    ],
                    width=4,
                ),
                dbc.Col(
                    [
                        html.Div(
                            [
                                html.H4(
                                    "Trial",
                                    style={
                                        "display": "inline-block",
                                        "marginRight": "15px",
                                    },
                                ),
                                dbc.RadioItems(
                                    id="target-lang",
                                    options=[
                                        {"label": "Python", "value": "python"},
                                        {"label": "C++", "value": "c_cpp"},
                                    ],
                                    value="c_cpp",
                                    inline=True,
                                    style={"display": "inline-block"},
                                ),
                            ]
                        ),
                        dbc.Input(
                            id="target-compile-cmd",
                            placeholder="コンパイルコマンド",
                            value="g++ -O3 target.cpp -o target",
                            style=cmd_style,
                            className="mb-1",
                        ),
                        dbc.Input(
                            id="target-run-cmd",
                            placeholder="実行コマンド",
                            value="./target",
                            style=cmd_style,
                            className="mb-2",
                        ),
                        create_editor(
                            "target-code",
                            "c_cpp",
                            "#include <iostream>\nusing namespace std;\nint main() {\n  int n; cin >> n;\n  cout << n << endl;\n  return 0;\n}\n",
                        ),
                    ],
                    width=4,
                ),
            ]
        ),
        dcc.Interval(id="progress-interval", interval=500, n_intervals=0),
        html.Div(id="progress-area", className="mt-4 mb-5"),
        html.Div(id="dummy-stop", style={"display": "none"}),
    ],
    fluid=True,
)


def update_lang_presets(lang, base_name):
    if lang == "python":
        return "", f"python3 {base_name}.py", "python"
    return f"g++ -O3 {base_name}.cpp -o {base_name}", f"./{base_name}", "c_cpp"


@app.callback(
    Output("gen-compile-cmd", "value"),
    Output("gen-run-cmd", "value"),
    Output("gen-code", "mode"),
    Input("gen-lang", "value"),
    prevent_initial_call=True,
)
def update_gen_lang(lang):
    return update_lang_presets(lang, "gen")


@app.callback(
    Output("correct-compile-cmd", "value"),
    Output("correct-run-cmd", "value"),
    Output("correct-code", "mode"),
    Input("correct-lang", "value"),
    prevent_initial_call=True,
)
def update_correct_lang(lang):
    return update_lang_presets(lang, "correct")


@app.callback(
    Output("target-compile-cmd", "value"),
    Output("target-run-cmd", "value"),
    Output("target-code", "mode"),
    Input("target-lang", "value"),
    prevent_initial_call=True,
)
def update_target_lang(lang):
    return update_lang_presets(lang, "target")


def compile_code(cmd, filename, code):
    filepath = os.path.join(TESTER_DIR, filename)
    hashpath = filepath + ".hash"
    current_hash = hashlib.md5(code.encode("utf-8")).hexdigest()

    if os.path.exists(filepath) and os.path.exists(hashpath):
        with open(hashpath, "r") as f:
            if f.read() == current_hash:
                return True, ""

    with open(filepath, "w") as f:
        f.write(code)

    if cmd and cmd.strip():
        res = subprocess.run(
            cmd, shell=True, cwd=TESTER_DIR, capture_output=True, text=True
        )
        if res.returncode != 0:
            return False, f"{filename} コンパイルエラー:\n{res.stderr}"

    with open(hashpath, "w") as f:
        f.write(current_hash)
    return True, ""


def run_tests_thread(
    max_cases, timeout_ms, cmds, codes, langs, use_prev, continue_on_err
):
    timeout_sec = timeout_ms / 1000.0
    APP_STATE["is_running"] = True
    APP_STATE["stop_requested"] = False
    APP_STATE["current_case"] = 0
    APP_STATE["case_results"] = []
    APP_STATE["error_case"] = None
    APP_STATE["start_time"] = time.time()

    if use_prev:
        actual_max_cases = len(APP_STATE["previous_inputs"])
    else:
        APP_STATE["previous_inputs"] = []
        actual_max_cases = max_cases

    APP_STATE["max_cases"] = actual_max_cases

    filenames = {
        "gen": f"gen.{'py' if langs['gen']=='python' else 'cpp'}",
        "correct": f"correct.{'py' if langs['correct']=='python' else 'cpp'}",
        "target": f"target.{'py' if langs['target']=='python' else 'cpp'}",
    }

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    history_dir = os.path.join(TESTER_DIR, "history", timestamp)
    os.makedirs(history_dir, exist_ok=True)
    for k in ["gen", "correct", "target"]:
        with open(os.path.join(history_dir, filenames[k]), "w") as f:
            f.write(codes[k])

    APP_STATE["message"] = "コンパイル中..."
    for key in ["gen", "correct", "target"]:
        if use_prev and key == "gen":
            continue
        success, err = compile_code(cmds[key + "_c"], filenames[key], codes[key])
        if not success:
            APP_STATE["error_case"] = {
                "case": 0,
                "reason": "Compile Error",
                "details": err,
            }
            APP_STATE["is_running"] = False
            return

    APP_STATE["message"] = "テスト実行中"
    for i in range(1, actual_max_cases + 1):
        if APP_STATE["stop_requested"]:
            APP_STATE["message"] = "停止しました"
            break

        APP_STATE["current_case"] = i

        # 1. 入力生成
        if use_prev:
            input_data = APP_STATE["previous_inputs"][i - 1]
        else:
            gen_res = subprocess.run(
                cmds["gen_r"],
                shell=True,
                cwd=TESTER_DIR,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
            )
            if gen_res.returncode != 0:
                APP_STATE["error_case"] = {
                    "case": i,
                    "reason": "Generator Error",
                    "details": gen_res.stderr,
                }
                break
            input_data = gen_res.stdout
            APP_STATE["previous_inputs"].append(input_data)

        # 2. 想定解 (Generator/Correctのエラーは致命的なので全体を停止)
        try:
            correct_res = subprocess.run(
                cmds["correct_r"],
                shell=True,
                cwd=TESTER_DIR,
                input=input_data,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
            )
            if correct_res.returncode != 0:
                APP_STATE["error_case"] = {
                    "case": i,
                    "reason": "Correct Code Error",
                    "details": correct_res.stderr,
                    "input": input_data,
                }
                break
            correct_output = correct_res.stdout
        except subprocess.TimeoutExpired:
            APP_STATE["error_case"] = {
                "case": i,
                "reason": "Correct Code TLE",
                "details": "Correctコードがタイムアウトしました。",
                "input": input_data,
            }
            break

        # 3. 対象コード
        target_status = "AC"
        details = ""
        target_output = ""
        try:
            target_res = subprocess.run(
                cmds["target_r"],
                shell=True,
                cwd=TESTER_DIR,
                input=input_data,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
            )
            if target_res.returncode != 0:
                target_status = "RE"
                details = target_res.stderr
            else:
                target_output = target_res.stdout
        except subprocess.TimeoutExpired:
            target_status = "TLE"
            details = "制限時間を超過しました。"

        if target_status == "AC" and correct_output.strip() != target_output.strip():
            target_status = "WA"

        result_data = {
            "case": i,
            "status": target_status,
            "input": input_data,
            "correct": correct_output,
            "target": target_output,
            "details": details,
        }

        if target_status != "AC" and not continue_on_err:
            reason_map = {
                "WA": "WA (出力不一致)",
                "RE": "RE (実行時エラー)",
                "TLE": "TLE (タイムアウト)",
            }
            APP_STATE["error_case"] = {
                **result_data,
                "reason": reason_map[target_status],
            }
            break

        APP_STATE["case_results"].append(result_data)
        if len(APP_STATE["case_results"]) > 100:
            APP_STATE["case_results"].pop(0)

    if not APP_STATE["stop_requested"] and not APP_STATE["error_case"]:
        APP_STATE["message"] = "完了"
    APP_STATE["is_running"] = False


@app.callback(
    Output("gen-only-result", "children"),
    Input("gen-only-button", "n_clicks"),
    State("gen-lang", "value"),
    State("gen-compile-cmd", "value"),
    State("gen-run-cmd", "value"),
    State("gen-code", "value"),
    prevent_initial_call=True,
)
def generate_only(n, lang, compile_cmd, run_cmd, code):
    filename = f"gen.{'py' if lang=='python' else 'cpp'}"
    success, msg = compile_code(compile_cmd, filename, code)
    if not success:
        return html.Pre(msg, style={"color": "red"})

    try:
        res = subprocess.run(
            run_cmd,
            shell=True,
            cwd=TESTER_DIR,
            capture_output=True,
            text=True,
            timeout=5,
        )
        if res.returncode != 0:
            return html.Pre(res.stderr, style={"color": "red"})

        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = os.path.join(TESTER_DIR, "inputs", f"input_{timestamp}.txt")
        with open(filepath, "w") as f:
            f.write(res.stdout)

        return dbc.Alert(
            [
                html.Div(
                    [
                        html.Strong(f"生成完了: {filepath} "),
                        dcc.Clipboard(
                            target_id="gen-only-out", style={"display": "inline-block"}
                        ),
                    ]
                ),
                html.Pre(
                    res.stdout,
                    id="gen-only-out",
                    style={
                        "backgroundColor": "#222",
                        "padding": "5px",
                        "marginTop": "5px",
                        "maxHeight": "150px",
                        "overflow": "auto",
                        "color": "#fff",
                        "marginBottom": "0",
                    },
                ),
            ],
            color="info",
            className="p-2 mb-1",
        )
    except Exception as e:
        return html.Pre(str(e), style={"color": "red"})


@app.callback(
    Output("dummy-stop", "children"),
    Input("stop-button", "n_clicks"),
    prevent_initial_call=True,
)
def stop_tests(n):
    APP_STATE["stop_requested"] = True
    return ""


@app.callback(
    Output("run-new-button", "disabled"),
    Output("run-prev-button", "disabled"),
    Output("progress-area", "children", allow_duplicate=True),
    Input("run-new-button", "n_clicks"),
    Input("run-prev-button", "n_clicks"),
    State("max-cases", "value"),
    State("timeout-ms", "value"),
    State("continue-on-error", "value"),
    State("gen-lang", "value"),
    State("gen-compile-cmd", "value"),
    State("gen-run-cmd", "value"),
    State("gen-code", "value"),
    State("correct-lang", "value"),
    State("correct-compile-cmd", "value"),
    State("correct-run-cmd", "value"),
    State("correct-code", "value"),
    State("target-lang", "value"),
    State("target-compile-cmd", "value"),
    State("target-run-cmd", "value"),
    State("target-code", "value"),
    prevent_initial_call=True,
)
def start_tests(
    n_new,
    n_prev,
    max_cases,
    timeout_ms,
    continue_on_err,
    glang,
    gc,
    gr,
    gcode,
    clang,
    cc,
    cr,
    ccode,
    tlang,
    tc,
    tr,
    tcode,
):
    trigger = ctx.triggered_id
    use_prev = trigger == "run-prev-button"

    if use_prev and not APP_STATE.get("previous_inputs"):
        return (
            False,
            False,
            dbc.Alert(
                "前回の入力データがありません。先に「新たなテスト実行」を行ってください。",
                color="warning",
            ),
        )

    if APP_STATE["is_running"]:
        return True, True, dash.no_update

    cmds = {
        "gen_c": gc,
        "gen_r": gr,
        "correct_c": cc,
        "correct_r": cr,
        "target_c": tc,
        "target_r": tr,
    }
    codes = {"gen": gcode, "correct": ccode, "target": tcode}
    langs = {"gen": glang, "correct": clang, "target": tlang}
    thread = threading.Thread(
        target=run_tests_thread,
        args=(max_cases, timeout_ms, cmds, codes, langs, use_prev, continue_on_err),
    )
    thread.start()
    return True, True, dash.no_update


@app.callback(
    Output("progress-area", "children"),
    Output("run-new-button", "disabled", allow_duplicate=True),
    Output("run-prev-button", "disabled", allow_duplicate=True),
    Input("progress-interval", "n_intervals"),
    prevent_initial_call=True,
)
def update_progress(n):
    if (
        not APP_STATE["is_running"]
        and APP_STATE["current_case"] == 0
        and not APP_STATE["error_case"]
    ):
        return dash.no_update, False, False

    layout = []

    pct = (
        0
        if APP_STATE["max_cases"] == 0
        else int((APP_STATE["current_case"] / APP_STATE["max_cases"]) * 100)
    )

    eta_str = ""
    if APP_STATE["is_running"] and APP_STATE["current_case"] > 0:
        elapsed = time.time() - APP_STATE["start_time"]
        time_per_case = elapsed / APP_STATE["current_case"]
        remain_sec = time_per_case * (
            APP_STATE["max_cases"] - APP_STATE["current_case"]
        )
        eta_str = f" (残り約 {int(remain_sec)}秒)"

    layout.append(
        html.H5(
            f"ステータス: {APP_STATE['message']} ({APP_STATE['current_case']} / {APP_STATE['max_cases']}){eta_str}"
        )
    )
    layout.append(
        dbc.Progress(
            value=pct,
            label=f"{pct}%",
            color="success" if not APP_STATE["stop_requested"] else "secondary",
            className="mb-4",
            striped=APP_STATE["is_running"],
            animated=APP_STATE["is_running"],
        )
    )

    # 「エラー時も続行」がオフの場合の致命的エラー表示
    if APP_STATE["error_case"]:
        err = APP_STATE["error_case"]
        err_body = []
        if "details" in err and err["details"]:
            err_body.append(
                html.Pre(
                    err["details"],
                    style={
                        "backgroundColor": "#333",
                        "color": "#fff",
                        "padding": "10px",
                    },
                )
            )
        if "input" in err or "correct" in err or "target" in err:
            cols = []
            if "input" in err:
                cols.append(
                    dbc.Col(
                        [
                            html.Div(
                                [
                                    html.Strong(
                                        "Input", style={"display": "inline-block"}
                                    ),
                                    dcc.Clipboard(
                                        target_id="err-in",
                                        style={
                                            "display": "inline-block",
                                            "marginLeft": "10px",
                                        },
                                    ),
                                ]
                            ),
                            html.Pre(
                                err["input"],
                                id="err-in",
                                style={
                                    "backgroundColor": "#333",
                                    "color": "#fff",
                                    "padding": "10px",
                                    "maxHeight": "300px",
                                    "overflow": "auto",
                                },
                            ),
                        ]
                    )
                )
            if "correct" in err:
                cols.append(
                    dbc.Col(
                        [
                            html.Div(
                                [
                                    html.Strong(
                                        "Correct Output",
                                        style={"display": "inline-block"},
                                    ),
                                    dcc.Clipboard(
                                        target_id="err-cor",
                                        style={
                                            "display": "inline-block",
                                            "marginLeft": "10px",
                                        },
                                    ),
                                ]
                            ),
                            html.Pre(
                                err["correct"],
                                id="err-cor",
                                style={
                                    "backgroundColor": "#333",
                                    "color": "#fff",
                                    "padding": "10px",
                                    "maxHeight": "300px",
                                    "overflow": "auto",
                                },
                            ),
                        ]
                    )
                )
            if "target" in err:
                cols.append(
                    dbc.Col(
                        [
                            html.Div(
                                [
                                    html.Strong(
                                        "Trial Output",
                                        style={"display": "inline-block"},
                                    ),
                                    dcc.Clipboard(
                                        target_id="err-tar",
                                        style={
                                            "display": "inline-block",
                                            "marginLeft": "10px",
                                        },
                                    ),
                                ]
                            ),
                            html.Pre(
                                err.get("target", ""),
                                id="err-tar",
                                style={
                                    "backgroundColor": "#442222",
                                    "color": "#fff",
                                    "padding": "10px",
                                    "maxHeight": "300px",
                                    "overflow": "auto",
                                },
                            ),
                        ]
                    )
                )
            err_body.append(dbc.Row(cols))

        layout.append(
            dbc.Alert(
                [
                    html.H4(
                        f"❌ ケース {err['case']}: {err['reason']}",
                        className="alert-heading",
                    ),
                    html.Hr(),
                ]
                + err_body,
                color="danger",
            )
        )

    elif (
        not APP_STATE["is_running"]
        and APP_STATE["current_case"] == APP_STATE["max_cases"]
        and not APP_STATE["stop_requested"]
    ):
        has_error = any(r["status"] != "AC" for r in APP_STATE["case_results"])
        if has_error:
            layout.append(
                dbc.Alert(
                    f"⚠️ 全 {APP_STATE['max_cases']} ケースの実行が完了しましたが、エラーが含まれています。",
                    color="warning",
                )
            )
        else:
            layout.append(
                dbc.Alert(
                    f"✅ 全 {APP_STATE['max_cases']} ケース通過しました！",
                    color="success",
                )
            )

    # 実行結果リスト (AtCoderライクな色付け)
    if APP_STATE["case_results"]:
        result_list = []
        for p in reversed(APP_STATE["case_results"]):
            st = p["status"]
            # 緑(#5cb85c), オレンジ(#f0ad4e)
            color = "#5cb85c" if st == "AC" else "#f0ad4e"

            cols = [
                dbc.Col(
                    [
                        html.Div(
                            [
                                html.Span(
                                    "Input",
                                    style={"fontSize": "0.9em", "color": "#aaa"},
                                ),
                                dcc.Clipboard(
                                    target_id=f"res-in-{p['case']}",
                                    style={
                                        "display": "inline-block",
                                        "marginLeft": "5px",
                                    },
                                ),
                            ]
                        ),
                        html.Pre(
                            p["input"],
                            id=f"res-in-{p['case']}",
                            style={
                                "backgroundColor": "#2b2b2b",
                                "color": "#fff",
                                "padding": "5px",
                                "maxHeight": "150px",
                                "overflow": "auto",
                            },
                        ),
                    ]
                ),
                dbc.Col(
                    [
                        html.Div(
                            [
                                html.Span(
                                    "Correct Output",
                                    style={"fontSize": "0.9em", "color": "#aaa"},
                                ),
                                dcc.Clipboard(
                                    target_id=f"res-cor-{p['case']}",
                                    style={
                                        "display": "inline-block",
                                        "marginLeft": "5px",
                                    },
                                ),
                            ]
                        ),
                        html.Pre(
                            p["correct"],
                            id=f"res-cor-{p['case']}",
                            style={
                                "backgroundColor": "#2b2b2b",
                                "color": "#fff",
                                "padding": "5px",
                                "maxHeight": "150px",
                                "overflow": "auto",
                            },
                        ),
                    ]
                ),
            ]

            if st != "AC":
                cols.append(
                    dbc.Col(
                        [
                            html.Div(
                                [
                                    html.Span(
                                        "Trial Output / Details",
                                        style={"fontSize": "0.9em", "color": "#aaa"},
                                    ),
                                    dcc.Clipboard(
                                        target_id=f"res-tar-{p['case']}",
                                        style={
                                            "display": "inline-block",
                                            "marginLeft": "5px",
                                        },
                                    ),
                                ]
                            ),
                            html.Pre(
                                (
                                    p.get("details")
                                    if st in ["RE", "TLE"]
                                    else p.get("target", "")
                                ),
                                id=f"res-tar-{p['case']}",
                                style={
                                    "backgroundColor": "#442222",
                                    "color": "#fff",
                                    "padding": "5px",
                                    "maxHeight": "150px",
                                    "overflow": "auto",
                                },
                            ),
                        ]
                    )
                )

            result_list.append(
                html.Details(
                    [
                        html.Summary(
                            [
                                f"ケース {p['case']} (",
                                html.Span(
                                    st,
                                    style={"color": color, "fontWeight": "bold"},
                                ),
                                ")",
                            ]
                        ),
                        dbc.Row(cols, className="mt-2"),
                    ],
                    style={
                        "marginBottom": "10px",
                        "padding": "10px",
                        "border": f"1px solid {color}",
                        "backgroundColor": "#222",
                    },
                )
            )
        layout.append(
            html.Div(
                [html.H5("テスト結果 (最新100件)")] + result_list,
                style={"marginTop": "20px"},
            )
        )

    return layout, APP_STATE["is_running"], APP_STATE["is_running"]


if __name__ == "__main__":
    app.run(debug=True, use_reloader=False)
