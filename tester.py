"""競技プログラミング用ランダムテスト照合ツールの起動エントリ。

実装は ``kyopuro_tester`` パッケージに分割している。
"""

import dash
import dash_bootstrap_components as dbc

from kyopuro_tester.callbacks import register_callbacks
from kyopuro_tester.config import ensure_dirs
from kyopuro_tester.layout import build_layout

ensure_dirs()

app = dash.Dash(__name__, external_stylesheets=[dbc.themes.DARKLY])
app.layout = build_layout()
register_callbacks(app)


if __name__ == "__main__":
    app.run(debug=True, use_reloader=False)
