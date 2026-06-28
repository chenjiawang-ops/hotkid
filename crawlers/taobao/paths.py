from pathlib import Path
from datetime import datetime
import os
import subprocess
import sys


def ensure_task_output_dir(base_dir: str) -> Path:
    ts = datetime.now().strftime("task_%Y-%m-%d_%H-%M-%S")
    path = Path(base_dir) / ts
    path.mkdir(parents=True, exist_ok=True)
    return path


def open_dir(path: str) -> None:
    p = str(Path(path).resolve())
    if sys.platform.startswith("win"):
        os.startfile(p)  # type: ignore
    elif sys.platform.startswith("darwin"):
        subprocess.Popen(["open", p])
    else:
        subprocess.Popen(["xdg-open", p])
