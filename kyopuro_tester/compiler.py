"""ソースの書き出しとコンパイル。"""

import hashlib
import os
import subprocess

from .config import COMPILE_TIMEOUT_SEC, TESTER_DIR


def compile_code(cmd, filename, code, timeout_sec=COMPILE_TIMEOUT_SEC):
    """コードを書き出し、必要ならコンパイルする。

    コードの md5 ハッシュを ``<filename>.hash`` に記録し、前回と同じなら
    再コンパイルを省略する。成功なら ``(True, "")``、失敗なら
    ``(False, エラーメッセージ)`` を返す。
    """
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
            return False, f"{filename} コンパイルがタイムアウトしました ({timeout_sec}秒)。"
        if res.returncode != 0:
            return False, f"{filename} コンパイルエラー:\n{res.stderr}"

    with open(hashpath, "w") as f:
        f.write(current_hash)
    return True, ""
