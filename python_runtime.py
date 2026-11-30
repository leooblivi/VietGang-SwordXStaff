"""Select the bundled interpreter or an existing source-install environment."""
import re
from pathlib import Path


def bundled_directory(root):
    root=Path(root).resolve()
    pointer=root/'runtime_path.txt'
    if not pointer.exists():return None
    relative=pointer.read_text(encoding='utf-8-sig').strip().replace('\\','/')
    if not re.fullmatch(r'_runtime/python-[0-9.]+-[a-f0-9]{12}',relative):
        raise ValueError('Đường dẫn Python kèm theo không hợp lệ. Hãy giải nén lại bản Portable.')
    directory=(root/relative).resolve()
    if not directory.is_relative_to(root):raise ValueError('Python nằm ngoài thư mục tool.')
    return directory


def executable(root,windowed=False):
    root=Path(root)
    bundle=bundled_directory(root)
    if bundle is not None:
        candidate=bundle/('pythonw.exe' if windowed else 'python.exe')
        if candidate.is_file():return str(candidate)
        raise FileNotFoundError('Thiếu Python kèm theo. Hãy giải nén toàn bộ ZIP Portable.')
    # Keep the old source distribution working for existing members.
    return str(root/'.venv'/'Scripts'/('pythonw.exe' if windowed else 'python.exe'))
