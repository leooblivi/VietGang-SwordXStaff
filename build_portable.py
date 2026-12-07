"""Bundle private CPython + installed dependencies; no global installer or PATH edits."""
import argparse
import hashlib
import io
import json
import os
import platform
import shutil
import sys
import zipfile
from pathlib import Path

from app_version import VERSION
from build_guild_package import ROOT,release_artifacts

ENTRY=r'''@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
if not exist "runtime_path.txt" goto missing
set /p VG_RUNTIME=<"runtime_path.txt"
if not exist "%VG_RUNTIME%\pythonw.exe" goto missing
start "" "%~dp0%VG_RUNTIME%\pythonw.exe" "%~dp0start_tool.py"
exit /b 0
:missing
echo Hay giai nen TOAN BO file ZIP Portable, roi mo lai MO_VIETGANG.cmd.
pause
exit /b 1
'''

GUIDE=f'''VIETGANG SWORDXSTAFF v{VERSION} — BẢN PORTABLE WINDOWS 64-BIT

CHỈ 2 BƯỚC ĐỂ MỞ TOOL
1. Giải nén TOÀN BỘ ZIP vào một thư mục riêng. Không chạy trong file ZIP.
2. Mở MO_VIETGANG.cmd. Python và thư viện đã có sẵn, không cần cài thêm,
   không cần Add to PATH, không cần chạy CAI_DAT.cmd.

CHUẨN BỊ GAME MỘT LẦN
- Cài LDPlayer 9 và tự đăng nhập game, chọn ngôn ngữ tiếng Việt.
- LDPlayer → Cài đặt → Mục khác → Debug ADB → Mở kết nối cục bộ → Lưu.
- Hiển thị → Ngang → 1600 × 900, DPI 240. Khởi động lại khi được yêu cầu.
- Trong tool: Kết nối LDPlayer → Kiểm tra kết nối.
  Xem HUONG_DAN.html nếu cần hình minh họa.

CHẠY
- Mở Phụ bản hằng ngày, chọn Núi Cơ Thần · Khó hoặc Di Tích Cung Điện Biển · Thường / Khó.
- Muốn đổi ải: dừng bot rồi chọn lại. Mục tiêu thành tích dùng chung;
  thời gian trung bình và lịch sử hiển thị riêng theo ải đang chọn.
- Nhập Hiện tại trong game và Đích → Đồng bộ lượt. Đích 0 = chạy không giới hạn.
- Muốn chạy thành tích nhanh: bật Chạy nhanh + Bỏ qua nhận thưởng.
- Để game ở màn Nhà hoặc màn phụ bản → Bắt đầu.
- Mở tool chưa chạy bot. Dấu × dừng bot và lưu tiến độ; thu nhỏ vẫn chạy.
- Sau reset tuần, dừng bot và đồng bộ lại số lượt game đang hiển thị.

CẬP NHẬT
- Phiên bản & cập nhật → Lưu repo & kiểm tra → Tải bản mới.
- Dừng bot → Cài gói & mở lại app. Tiến độ và thiết lập vẫn được giữ.
- Hoặc chọn ZIP Portable bản mới tải từ GitHub Releases.
- Không xóa/mang riêng các file trong _runtime: đó là Python đi kèm tool.

Repo: https://github.com/leooblivi/VietGang-SwordXStaff
Tải bản mới: https://github.com/leooblivi/VietGang-SwordXStaff/releases/latest
Gói không chứa tài khoản game, tiến độ hoặc dữ liệu nhân vật của người tạo.
'''


def file_hash(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def runtime_files():
    base=Path(sys.base_prefix)
    cache=ROOT/'.portable_cache';cache.mkdir(exist_ok=True)
    standard_zip=cache/'stdlib.zip'
    py_version='python%d%d' % sys.version_info[:2]
    existing=base/(py_version+'.zip')
    if existing.is_file():shutil.copy2(existing,standard_zip)
    else:
        excluded={'site-packages','__pycache__','test','tests','idlelib','turtledemo','ensurepip'}
        with zipfile.ZipFile(standard_zip,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
            for path in sorted((base/'Lib').rglob('*')):
                relative=path.relative_to(base/'Lib')
                if not path.is_file() or set(relative.parts)&excluded or path.suffix in {'.pyc','.pyo'}:continue
                info=zipfile.ZipInfo(relative.as_posix(),date_time=(2020,1,1,0,0,0))
                info.compress_type=zipfile.ZIP_DEFLATED
                archive.writestr(info,path.read_bytes())
    files={py_version+'.zip':standard_zip}
    for name in ('python.exe','pythonw.exe','python3.dll',py_version+'.dll','vcruntime140.dll','vcruntime140_1.dll','LICENSE.txt'):
        path=base/name
        if path.is_file():files[name]=path
    for path in sorted((base/'DLLs').rglob('*')):
        if path.is_file() and path.suffix.lower() in {'.dll','.pyd'}:
            files['DLLs/'+path.relative_to(base/'DLLs').as_posix()]=path
    if (base/'tcl').is_dir():
        for path in sorted((base/'tcl').rglob('*')):
            if path.is_file():files['tcl/'+path.relative_to(base/'tcl').as_posix()]=path
    site=ROOT/'.venv/Lib/site-packages'
    if not site.is_dir():site=base/'Lib/site-packages'
    for path in sorted(site.rglob('*')):
        relative=path.relative_to(site)
        if not path.is_file() or '__pycache__' in relative.parts or path.suffix in {'.pyc','.pyo'} or path.name=='direct_url.json':continue
        files['Lib/site-packages/'+relative.as_posix()]=path
    system=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'
    for name in ('msvcp140.dll','msvcp140_1.dll','msvcp140_2.dll','concrt140.dll'):
        if (system/name).is_file():files[name]=system/name
    files[py_version+'._pth']=(py_version+'.zip\nDLLs\nLib/site-packages\n.\n../../\n../../app\nimport site\n').encode()
    for required in ('python.exe','pythonw.exe',py_version+'.dll','DLLs/_tkinter.pyd'):
        if required not in files:raise RuntimeError('Thiếu thành phần Python: '+required)
    hashes={name:file_hash(value) if isinstance(value,Path) else hashlib.sha256(value).hexdigest() for name,value in files.items()}
    fingerprint=hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()[:12]
    runtime_id='python-%s-%s' % (platform.python_version(),fingerprint)
    return runtime_id,files,hashes


def build(output_directory):
    if sys.platform!='win32' or platform.machine().upper() not in {'AMD64','X86_64'}:
        raise RuntimeError('Hãy build bằng Python Windows x64.')
    output=Path(output_directory);output.mkdir(parents=True,exist_ok=True)
    code,source=release_artifacts(output)
    runtime_id,runtime,hashes=runtime_files()
    prefix='VietGang SwordXStaff/'
    with zipfile.ZipFile(code) as archive:
        files={name[len(prefix):]:archive.read(name) for name in archive.namelist() if name!=prefix+'release-manifest.json'}
    files.pop('CAI_DAT.cmd',None);files.pop('VietGang SwordXStaff.cmd',None)
    files['MO_VIETGANG.cmd']=ENTRY.replace('\n','\r\n').encode()
    files['runtime_path.txt']=('_runtime\\'+runtime_id+'\n').encode()
    files['README.txt']=files['BAT_DAU_O_DAY.txt']=GUIDE.replace('\n','\r\n').encode('utf-8-sig')
    for name,value in runtime.items():files['_runtime/'+runtime_id+'/'+name]=value
    manifest=dict(format=1,version=VERSION,files={name:(hashes[name.split('/',2)[2]] if name.startswith('_runtime/') else hashlib.sha256(value).hexdigest()) for name,value in files.items()})
    portable=output/f'VietGang-SwordXStaff-v{VERSION}-Portable.zip'
    with zipfile.ZipFile(portable,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for name,value in files.items():
            if isinstance(value,Path):archive.write(value,prefix+name)
            else:archive.writestr(prefix+name,value)
        archive.writestr(prefix+'release-manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    (output/'VietGang-Huong-dan-Portable.txt').write_text(GUIDE,encoding='utf-8-sig')
    (output/'SHA256SUMS.txt').write_text(''.join(file_hash(path)+'  '+path.name+'\n' for path in (portable,code,source)),encoding='utf-8')
    print(json.dumps(dict(portable=str(portable),zip_mb=round(portable.stat().st_size/1048576,1),runtime=runtime_id,files=len(files))))
    return portable


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output-dir',type=Path,default=ROOT/'output')
    build(parser.parse_args().output_dir)
