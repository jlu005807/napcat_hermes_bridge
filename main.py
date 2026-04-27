"""
项目启动入口。

核心源码位于 src/ 目录。
保留这个根目录 main.py 是为了继续支持：

    python main.py
"""

from __future__ import annotations

import runpy
import sys
from pathlib import Path


def main() -> None:
    """把 src 加入 sys.path，然后运行 src/app.py。"""
    project_root = Path(__file__).resolve().parent
    src_dir = project_root / "src"

    sys.path.insert(0, str(src_dir))
    runpy.run_path(str(src_dir / "app.py"), run_name="__main__")


if __name__ == "__main__":
    main()
