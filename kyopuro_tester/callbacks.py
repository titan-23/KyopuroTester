"""Dash コールバックの登録。"""

import datetime
import os
import subprocess
import threading

import dash
import dash_bootstrap_components as dbc
from dash import Input, Output, State, ctx, dcc, html

from . import styles
from .compiler import compile_code
from .config import GEN_ONLY_TIMEOUT_SEC, INPUTS_DIR, TESTER_DIR
from .presets import source_filename, update_lang_presets
from .runner import run_tests_thread
from .state import session
from .views import render_header_area, render_results_area


def register_callbacks(app):
    """``app`` に全コールバックを登録する。"""

    def _make_lang_callback(prefix):
        @app.callback(
            Output(f"{prefix}-compile-cmd", "value"),
            Output(f"{prefix}-run-cmd", "value"),
            Output(f"{prefix}-code", "mode"),
            Input(f"{prefix}-lang", "value"),
            prevent_initial_call=True,
        )
        def _update_lang(lang):
            return update_lang_presets(lang, prefix)

        return _update_lang

    # gen/correct/target の言語切り替えでコマンドとエディタのモードを更新する。
    for prefix in ["gen", "correct", "target"]:
        _make_lang_callback(prefix)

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
        filename = source_filename("gen", lang)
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
                timeout=GEN_ONLY_TIMEOUT_SEC,
            )
            if res.returncode != 0:
                return html.Pre(res.stderr, style={"color": "red"})

            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filepath = os.path.join(INPUTS_DIR, f"input_{timestamp}.txt")
            with open(filepath, "w") as f:
                f.write(res.stdout)

            return dbc.Alert(
                [
                    html.Div(
                        [
                            html.Strong(f"生成完了: {filepath} "),
                            dcc.Clipboard(
                                target_id="gen-only-out",
                                style={"display": "inline-block"},
                            ),
                        ]
                    ),
                    html.Pre(
                        res.stdout,
                        id="gen-only-out",
                        style={
                            "backgroundColor": styles.BG_CASE,
                            "padding": "5px",
                            "marginTop": "5px",
                            "maxHeight": "150px",
                            "overflow": "auto",
                            "color": styles.TEXT_LIGHT,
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
        session.request_stop()
        return ""

    @app.callback(
        Output("run-new-button", "disabled"),
        Output("run-prev-button", "disabled"),
        Output("progress-header", "children", allow_duplicate=True),
        Output("progress-interval", "disabled", allow_duplicate=True),
        Output("results-counter", "data", allow_duplicate=True),
        Input("run-new-button", "n_clicks"),
        Input("run-prev-button", "n_clicks"),
        State("max-cases", "value"),
        State("timeout-ms", "value"),
        State("continue-on-error", "value"),
        State("run-unordered", "value"),
        State("parallel-count", "value"),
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
        unordered,
        workers,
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
        use_prev = ctx.triggered_id == "run-prev-button"

        if use_prev and not session.has_previous_inputs():
            return (
                False,
                False,
                dbc.Alert(
                    "前回の入力データがありません。"
                    "先に「新たなテスト実行」を行ってください。",
                    color="warning",
                ),
                dash.no_update,
                dash.no_update,
            )

        # 実行中なら二重起動を防ぐ。try_start が実行状態への移行を担う。
        if not session.try_start():
            return True, True, dash.no_update, dash.no_update, dash.no_update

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
        workers = max(1, int(workers or 1))
        thread = threading.Thread(
            target=run_tests_thread,
            args=(
                max_cases,
                timeout_ms,
                cmds,
                codes,
                langs,
                use_prev,
                continue_on_err,
                bool(unordered),
                workers,
            ),
            daemon=True,
        )
        thread.start()
        # タイマーを動かし、結果カウンタを戻して初回の一覧描画を促す。
        return True, True, dash.no_update, False, -1

    @app.callback(
        Output("progress-header", "children"),
        Output("run-new-button", "disabled", allow_duplicate=True),
        Output("run-prev-button", "disabled", allow_duplicate=True),
        Output("progress-interval", "disabled"),
        Input("progress-interval", "n_intervals"),
        prevent_initial_call=True,
    )
    def update_header(n):
        snap = session.snapshot()

        # アイドル状態。描画せず、タイマーを止める。
        if not snap.is_running and snap.current_case == 0 and not snap.error_case:
            return dash.no_update, False, False, True

        # 実行後の最終状態は描画済み。再描画もせずタイマーを止める。
        if not snap.is_running and snap.render_finalized:
            return dash.no_update, False, False, True

        header = render_header_area(snap)

        if not snap.is_running:
            # 実行が終わった。最終フレームを 1 回だけ描画してタイマーを止める。
            session.finalize_render()
            return header, False, False, True

        # 実行中。描画を続け、ボタンは無効、タイマーは動かす。
        return header, True, True, False

    @app.callback(
        Output("progress-results", "children"),
        Output("results-counter", "data"),
        Input("progress-interval", "n_intervals"),
        State("results-counter", "data"),
        prevent_initial_call=True,
    )
    def update_results(n, last_counter):
        snap = session.snapshot()
        # 結果が増えていなければ重い一覧の再構築を省く。
        if snap.results_appended == last_counter:
            return dash.no_update, dash.no_update
        return render_results_area(snap.case_results), snap.results_appended
