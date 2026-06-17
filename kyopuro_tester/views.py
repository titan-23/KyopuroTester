"""進捗・エラー・結果一覧の描画。

いずれも :meth:`kyopuro_tester.state.TestSession.snapshot` が返す写しを
受け取り、Dash のコンポーネント木を返す。状態の更新はしない。

描画は 2 つの領域に分かれる。

- :func:`render_header_area`: ステータス、進捗バー、終了時のまとめ。毎回更新する。
- :func:`render_results_area`: 結果一覧。件数が増えたときだけ更新する。
"""

import time

import dash_bootstrap_components as dbc
from dash import dcc, html

from . import styles


def _clipboard(target_id, margin_left):
    return dcc.Clipboard(
        target_id=target_id,
        style={"display": "inline-block", "marginLeft": margin_left},
    )


def _pre(content, target_id, bg, padding, max_height):
    return html.Pre(
        content,
        id=target_id,
        style={
            "backgroundColor": bg,
            "color": styles.TEXT_LIGHT,
            "padding": padding,
            "maxHeight": max_height,
            "overflow": "auto",
        },
    )


def _error_column(label, content, target_id, bg):
    """致命的エラー表示の 1 列。見出しは太字、本文は広め。"""
    header = html.Div(
        [
            html.Strong(label, style={"display": "inline-block"}),
            _clipboard(target_id, "10px"),
        ]
    )
    return dbc.Col([header, _pre(content, target_id, bg, "10px", "300px")])


def _result_column(label, content, target_id, bg):
    """結果一覧の 1 列。見出しは控えめ、本文はやや小さめ。"""
    header = html.Div(
        [
            html.Span(label, style={"fontSize": "0.9em", "color": styles.TEXT_MUTED}),
            _clipboard(target_id, "5px"),
        ]
    )
    return dbc.Col([header, _pre(content, target_id, bg, "5px", "150px")])


def _progress_bar(snap):
    """ステータス行と進捗バーを返す。"""
    if snap.max_cases == 0:
        pct = 0
    else:
        pct = int((snap.current_case / snap.max_cases) * 100)

    eta_str = ""
    if snap.is_running and snap.current_case > 0:
        elapsed = time.time() - snap.start_time
        time_per_case = elapsed / snap.current_case
        remain_sec = time_per_case * (snap.max_cases - snap.current_case)
        eta_str = f" (残り約 {int(remain_sec)}秒)"

    return [
        html.H5(
            f"ステータス: {snap.message} "
            f"({snap.current_case} / {snap.max_cases}){eta_str}"
        ),
        dbc.Progress(
            value=pct,
            label=f"{pct}%",
            color="success" if not snap.stop_requested else "secondary",
            className="mb-4",
            striped=snap.is_running,
            animated=snap.is_running,
        ),
    ]


def render_error(err):
    """「エラー時も続行」がオフのときの致命的エラー表示を返す。"""
    err_body = []
    if err.get("details"):
        err_body.append(
            html.Pre(
                err["details"],
                style={
                    "backgroundColor": styles.BG_BLOCK,
                    "color": styles.TEXT_LIGHT,
                    "padding": "10px",
                },
            )
        )

    if "input" in err or "correct" in err or "target" in err:
        cols = []
        if "input" in err:
            cols.append(_error_column("Input", err["input"], "err-in", styles.BG_BLOCK))
        if "correct" in err:
            cols.append(
                _error_column(
                    "Correct Output", err["correct"], "err-cor", styles.BG_BLOCK
                )
            )
        if "target" in err:
            cols.append(
                _error_column(
                    "Trial Output", err.get("target", ""), "err-tar", styles.BG_ERROR
                )
            )
        err_body.append(dbc.Row(cols))

    return dbc.Alert(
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


def render_completion(snap):
    """全ケース完了時のまとめ表示を返す。"""
    has_error = any(r["status"] != "AC" for r in snap.case_results)
    if has_error:
        return dbc.Alert(
            f"⚠️ 全 {snap.max_cases} ケースの実行が完了しましたが、"
            "エラーが含まれています。",
            color="warning",
        )
    return dbc.Alert(
        f"✅ 全 {snap.max_cases} ケース通過しました！",
        color="success",
    )


def render_header_area(snap):
    """ステータス、進捗バー、終了時のまとめをまとめて返す。"""
    layout = _progress_bar(snap)

    if snap.error_case:
        layout.append(render_error(snap.error_case))
    elif (
        not snap.is_running
        and snap.current_case == snap.max_cases
        and not snap.stop_requested
    ):
        layout.append(render_completion(snap))

    return layout


def _render_case(p):
    """1 ケース分の折りたたみ表示を返す。"""
    st = p["status"]
    color = styles.AC_COLOR if st == "AC" else styles.NG_COLOR

    cols = [
        _result_column("Input", p["input"], f"res-in-{p['case']}", styles.BG_PANEL),
        _result_column(
            "Correct Output", p["correct"], f"res-cor-{p['case']}", styles.BG_PANEL
        ),
    ]
    if st != "AC":
        content = p.get("details") if st in ["RE", "TLE"] else p.get("target", "")
        cols.append(
            _result_column(
                "Trial Output / Details",
                content,
                f"res-tar-{p['case']}",
                styles.BG_ERROR,
            )
        )

    return html.Details(
        [
            html.Summary(
                [
                    f"ケース {p['case']} (",
                    html.Span(st, style={"color": color, "fontWeight": "bold"}),
                    ")",
                ]
            ),
            dbc.Row(cols, className="mt-2"),
        ],
        style={
            "marginBottom": "10px",
            "padding": "10px",
            "border": f"1px solid {color}",
            "backgroundColor": styles.BG_CASE,
        },
    )


def render_results_area(case_results):
    """結果一覧 (最新を上に) を返す。空なら空リストを返す。"""
    if not case_results:
        return []
    result_list = [_render_case(p) for p in reversed(case_results)]
    return html.Div(
        [html.H5("テスト結果 (最新100件)")] + result_list,
        style={"marginTop": "20px"},
    )
