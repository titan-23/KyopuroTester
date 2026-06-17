"""言語ごとのコマンド既定値とエディタ生成。"""

import dash_ace

# Dash の言語ラジオが返す値と、ソースの拡張子・エディタのモードの対応。
PYTHON = "python"
CPP = "c_cpp"


def source_ext(lang):
    """言語からソースファイルの拡張子を返す。"""
    return "py" if lang == PYTHON else "cpp"


def source_filename(base_name, lang):
    """言語に応じたソースファイル名を返す。"""
    return f"{base_name}.{source_ext(lang)}"


def update_lang_presets(lang, base_name):
    """言語に応じたコンパイルコマンド、実行コマンド、エディタのモードを返す。"""
    if lang == PYTHON:
        return "", f"python3 {base_name}.py", PYTHON
    return f"g++ -O3 {base_name}.cpp -o {base_name}", f"./{base_name}", CPP


def create_editor(editor_id, mode, default_val):
    """コード編集用の Ace エディタを生成する。"""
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
