"""別スレッドで動くテスト実行本体。

実行モードは 2 つ。

- 順次 (順不同 OFF): 入力生成だけ並列で先回りし、想定解・対象は添字順に
  1 件ずつ実行する。実行時間の計測が他のケースと競合しないので TLE 判定が
  正確になる。
- 順不同 (順不同 ON): gen+correct+target+比較を 1 ケース単位で並列実行する。
  速いが、対象コードが CPU を奪い合うため TLE 判定は不正確になる。

入力生成はどちらのモードでも並列に行う。
"""

import datetime
import os
import shutil
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from .compiler import compile_code
from .config import HISTORY_DIR, HISTORY_KEEP, TESTER_DIR
from .presets import source_filename
from .state import session

# 対象コードのステータスから、致命的エラー時に表示する理由への対応。
REASON_MAP = {
    "WA": "WA (出力不一致)",
    "RE": "RE (実行時エラー)",
    "TLE": "TLE (タイムアウト)",
}


def _prune_history(keep):
    """古い履歴ディレクトリを ``keep`` 件まで残して削除する。"""
    if not keep:
        return
    try:
        entries = [
            d
            for d in os.listdir(HISTORY_DIR)
            if os.path.isdir(os.path.join(HISTORY_DIR, d))
        ]
    except FileNotFoundError:
        return
    entries.sort()  # タイムスタンプ名なので辞書順が時系列順。
    for old in entries[:-keep]:
        shutil.rmtree(os.path.join(HISTORY_DIR, old), ignore_errors=True)


def _save_history(filenames, codes):
    """実行時のコードをタイムスタンプ付きで履歴に残す。"""
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    history_dir = os.path.join(HISTORY_DIR, timestamp)
    os.makedirs(history_dir, exist_ok=True)
    for key in ["gen", "correct", "target"]:
        with open(os.path.join(history_dir, filenames[key]), "w") as f:
            f.write(codes[key])
    _prune_history(HISTORY_KEEP)


def _compile_all(cmds, codes, filenames, use_prev):
    """gen/correct/target を順にコンパイルする。

    前回入力を使う場合は gen のコンパイルを省く。失敗時はエラー内容を
    セッションに記録して ``False`` を返す。
    """
    for key in ["gen", "correct", "target"]:
        if use_prev and key == "gen":
            continue
        success, err = compile_code(cmds[key + "_c"], filenames[key], codes[key])
        if not success:
            session.set_error({"case": 0, "reason": "Compile Error", "details": err})
            return False
    return True


def _gen_input(cmd, timeout_sec, case):
    """入力を生成し ``(input_data, error)`` を返す。"""
    try:
        res = subprocess.run(
            cmd,
            shell=True,
            cwd=TESTER_DIR,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
    except subprocess.TimeoutExpired:
        return None, {
            "case": case,
            "reason": "Generator TLE",
            "details": "ジェネレータがタイムアウトしました。",
        }
    if res.returncode != 0:
        return None, {
            "case": case,
            "reason": "Generator Error",
            "details": res.stderr,
        }
    return res.stdout, None


def _run_correct(cmd, input_data, timeout_sec, case):
    """想定解を実行し ``(output, error)`` を返す。"""
    try:
        res = subprocess.run(
            cmd,
            shell=True,
            cwd=TESTER_DIR,
            input=input_data,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
    except subprocess.TimeoutExpired:
        return None, {
            "case": case,
            "reason": "Correct Code TLE",
            "details": "Correctコードがタイムアウトしました。",
            "input": input_data,
        }
    if res.returncode != 0:
        return None, {
            "case": case,
            "reason": "Correct Code Error",
            "details": res.stderr,
            "input": input_data,
        }
    return res.stdout, None


def _run_target(cmd, input_data, timeout_sec):
    """対象コードを実行し ``(status, details, output)`` を返す。"""
    try:
        res = subprocess.run(
            cmd,
            shell=True,
            cwd=TESTER_DIR,
            input=input_data,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
    except subprocess.TimeoutExpired:
        return "TLE", "制限時間を超過しました。", ""

    if res.returncode != 0:
        return "RE", res.stderr, ""
    return "AC", "", res.stdout


def _check_case(cmds, timeout_sec, case, input_data, continue_on_err):
    """想定解と対象コードを実行して 1 ケースを判定する。

    ``(result_data, fatal_error)`` を返す。``fatal_error`` が真なら実行を
    止めるべきエラー。想定解の失敗時は ``result_data`` は ``None``。
    """
    correct_output, err = _run_correct(cmds["correct_r"], input_data, timeout_sec, case)
    if err:
        return None, err

    status, details, target_output = _run_target(
        cmds["target_r"], input_data, timeout_sec
    )
    if status == "AC" and correct_output.strip() != target_output.strip():
        status = "WA"

    result_data = {
        "case": case,
        "status": status,
        "input": input_data,
        "correct": correct_output,
        "target": target_output,
        "details": details,
    }

    if status != "AC" and not continue_on_err:
        return result_data, {**result_data, "reason": REASON_MAP[status]}
    return result_data, None


def _run_ordered(actual_max, cmds, timeout_sec, use_prev, continue_on_err, workers):
    """順次モード。入力生成は並列で先回りし、判定は添字順に 1 件ずつ行う。"""
    if use_prev:
        # 生成なし。確認だけを順次に行う。
        for i in range(1, actual_max + 1):
            if session.is_stop_requested():
                session.set_message("停止しました")
                return
            session.set_current_case(i)
            input_data = session.get_previous_input(i - 1)
            result_data, fatal = _check_case(
                cmds, timeout_sec, i, input_data, continue_on_err
            )
            if fatal:
                session.set_error(fatal)
                return
            if result_data:
                session.add_result(result_data)
        return

    # 生成を look_ahead 件だけ先回りさせ、判定の裏で次の入力を作る。
    look_ahead = max(workers, 1)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        gen_futures = {}
        next_submit = 1

        def fill(upto):
            nonlocal next_submit
            while next_submit <= actual_max and next_submit <= upto:
                gen_futures[next_submit] = pool.submit(
                    _gen_input, cmds["gen_r"], timeout_sec, next_submit
                )
                next_submit += 1

        fill(look_ahead)
        for i in range(1, actual_max + 1):
            if session.is_stop_requested():
                session.set_message("停止しました")
                break
            session.set_current_case(i)

            input_data, err = gen_futures.pop(i).result()
            if err:
                session.set_error(err)
                break
            session.set_generated_input(i, input_data)
            fill(i + look_ahead)

            result_data, fatal = _check_case(
                cmds, timeout_sec, i, input_data, continue_on_err
            )
            if fatal:
                session.set_error(fatal)
                break
            if result_data:
                session.add_result(result_data)

        pool.shutdown(wait=False, cancel_futures=True)


def _run_unordered(actual_max, cmds, timeout_sec, use_prev, continue_on_err, workers):
    """順不同モード。1 ケースを丸ごと並列実行する。完了順に結果を取り込む。"""
    cancel = threading.Event()

    def work(case):
        if cancel.is_set() or session.is_stop_requested():
            return case, "skipped", None
        if use_prev:
            input_data = session.get_previous_input(case - 1)
        else:
            input_data, err = _gen_input(cmds["gen_r"], timeout_sec, case)
            if err:
                return case, "fatal", err
            session.set_generated_input(case, input_data)
        result_data, fatal = _check_case(
            cmds, timeout_sec, case, input_data, continue_on_err
        )
        if fatal:
            return case, "fatal", fatal
        return case, "result", result_data

    completed = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(work, i) for i in range(1, actual_max + 1)]
        try:
            for fut in as_completed(futures):
                _, kind, payload = fut.result()
                if kind == "skipped":
                    continue
                if session.is_stop_requested():
                    session.set_message("停止しました")
                    break
                if kind == "fatal":
                    session.set_error(payload)
                    break
                if payload:
                    session.add_result(payload)
                completed += 1
                session.set_current_case(completed)
        finally:
            cancel.set()
            pool.shutdown(wait=False, cancel_futures=True)


def _run(
    max_cases, timeout_sec, cmds, codes, langs, use_prev, continue_on_err, unordered, workers
):
    """テスト実行の本体。エラーや停止はセッションに記録する。"""
    actual_max_cases = session.begin_run(max_cases, use_prev)

    filenames = {
        key: source_filename(key, langs[key]) for key in ["gen", "correct", "target"]
    }
    _save_history(filenames, codes)

    session.set_message("コンパイル中...")
    if not _compile_all(cmds, codes, filenames, use_prev):
        return

    session.set_message("テスト実行中")
    runner = _run_unordered if unordered else _run_ordered
    runner(actual_max_cases, cmds, timeout_sec, use_prev, continue_on_err, workers)


def run_tests_thread(
    max_cases,
    timeout_ms,
    cmds,
    codes,
    langs,
    use_prev,
    continue_on_err,
    unordered,
    workers,
):
    """テストを最大 ``max_cases`` 件まで実行する。

    別スレッドから呼び出す前提。進捗はすべてセッションに書き込む。
    予期しない例外でも ``finish_run`` で実行状態を確実に解除する。
    """
    try:
        _run(
            max_cases,
            timeout_ms / 1000.0,
            cmds,
            codes,
            langs,
            use_prev,
            continue_on_err,
            unordered,
            max(1, int(workers)),
        )
    except Exception as e:  # 想定外の失敗でも UI を固めない。
        session.set_error(
            {
                "case": session.snapshot().current_case,
                "reason": "Internal Error",
                "details": str(e),
            }
        )
    finally:
        session.finish_run()
