"""The portable launcher uses its own Python and libraries, never system Python."""
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))

if __name__=='__main__':
    try:
        from launcher import main
        main()
    except Exception:
        import traceback
        (ROOT/'startup-error.log').write_text(traceback.format_exc(),encoding='utf-8')
        import ctypes
        ctypes.windll.user32.MessageBoxW(None,'Không mở được VietGang. Xem startup-error.log trong thư mục tool.','VietGang SwordXStaff',0x10)
