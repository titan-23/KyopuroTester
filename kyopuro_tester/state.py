"""テスト実行の進捗を保持する共有状態。

UI スレッド (Dash コールバック) とワーカースレッド
(:func:`kyopuro_tester.runner.run_tests_thread`) が 1 つの
:class:`TestSession` を共有する。読み書きは 1 つのロックで保護する。
描画側は :meth:`TestSession.snapshot` で一貫した写しを取り、ロックの外で
描画する。
"""

import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import List, Optional

from .config import MAX_RESULTS


@dataclass
class Snapshot:
    """ある時点の状態の写し。描画はこれだけを読む。"""

    is_running: bool
    stop_requested: bool
    current_case: int
    max_cases: int
    case_results: List[dict]
    error_case: Optional[dict]
    message: str
    start_time: float
    render_finalized: bool
    results_appended: int


class TestSession:
    """テスト実行の進捗。すべての操作はロックで保護する。"""

    def __init__(self):
        self._lock = threading.Lock()
        self.is_running = False
        self.stop_requested = False
        self.current_case = 0
        self.max_cases = 0
        self.case_results = deque(maxlen=MAX_RESULTS)
        self.error_case = None
        self.message = ""
        # 「前と同じ入力で実行」用に、確定した入力を添字順で保持する。
        self.previous_inputs = []
        # 実行中に生成した入力。並列生成で順不同に届くため添字をキーにする。
        self._gen_inputs = {}
        self.start_time = 0.0
        # 実行終了後の最終フレームを描画済みかどうか。
        self.render_finalized = True
        # これまでに追加した結果の総数。上限超過で古いものを捨てても増え続ける。
        # 結果一覧を「増えたときだけ」再描画する判定に使う。
        self.results_appended = 0

    # --- UI スレッドから呼ぶ ---

    def try_start(self):
        """実行中でなければ実行状態へ移し ``True`` を返す。実行中なら ``False``。"""
        with self._lock:
            if self.is_running:
                return False
            self.is_running = True
            self.render_finalized = False
            return True

    def has_previous_inputs(self):
        with self._lock:
            return bool(self.previous_inputs)

    def request_stop(self):
        with self._lock:
            self.stop_requested = True

    def finalize_render(self):
        with self._lock:
            self.render_finalized = True

    def snapshot(self):
        with self._lock:
            return Snapshot(
                is_running=self.is_running,
                stop_requested=self.stop_requested,
                current_case=self.current_case,
                max_cases=self.max_cases,
                case_results=list(self.case_results),
                error_case=self.error_case,
                message=self.message,
                start_time=self.start_time,
                render_finalized=self.render_finalized,
                results_appended=self.results_appended,
            )

    # --- ワーカースレッドから呼ぶ ---

    def begin_run(self, max_cases, use_prev):
        """実行開始時の初期化。実際に回すケース数を返す。

        ``use_prev`` が偽のときだけ前回入力を捨てる。
        """
        with self._lock:
            self.stop_requested = False
            self.current_case = 0
            self.case_results = deque(maxlen=MAX_RESULTS)
            self.results_appended = 0
            self.error_case = None
            self.start_time = time.time()
            self._gen_inputs = {}
            if use_prev:
                actual = len(self.previous_inputs)
            else:
                self.previous_inputs = []
                actual = max_cases
            self.max_cases = actual
            return actual

    def set_message(self, message):
        with self._lock:
            self.message = message

    def set_current_case(self, index):
        with self._lock:
            self.current_case = index

    def set_error(self, error):
        with self._lock:
            self.error_case = error

    def is_stop_requested(self):
        with self._lock:
            return self.stop_requested

    def get_previous_input(self, index):
        with self._lock:
            return self.previous_inputs[index]

    def set_generated_input(self, index, data):
        """生成した入力を添字付きで記録する。並列生成でも順序を失わない。"""
        with self._lock:
            self._gen_inputs[index] = data

    def add_result(self, result):
        with self._lock:
            self.case_results.append(result)
            self.results_appended += 1

    def finish_run(self):
        """実行終了時の後始末。例外時も含めて必ず呼ぶ。"""
        with self._lock:
            # 生成した入力を添字順に並べ、次回の「前と同じ入力で実行」に備える。
            # 生成がなければ (前回入力での実行など) previous_inputs は触らない。
            if self._gen_inputs:
                self.previous_inputs = [
                    self._gen_inputs[k] for k in sorted(self._gen_inputs)
                ]
            if not self.stop_requested and self.error_case is None:
                self.message = "完了"
            self.is_running = False


# アプリ全体で 1 つの実行状態を共有する。
session = TestSession()
