"""Export only application source/assets. Never include local accounts or progress."""
from pathlib import Path
import hashlib
import json
import shutil
import zipfile
from app_version import VERSION,GITHUB_REPOSITORY
ROOT=Path(__file__).resolve().parent
OUTPUT=ROOT/'output'/f'VietGang-SwordXStaff-v{VERSION}.zip'
ROOT_FILES=['launcher.py','bot_manager.py','dashboard.py','dashboard_v3.py','dashboard_actions.py','game_ui.py',
            'profile_scan.py','user_guide.py','requirements.txt','HUONG_DAN.html',
            'app_version.py','update_ui.py','update_helper.py','python_runtime.py','start_tool.py']
APP_FILES=['adbtools.py','auto_pb.py','run_control.py','process_lock.py','round_history.py',
           'daily_rewards.py','daily_purchase.py','local_ocr.py','read_screen.ps1','result_likes.py',
           'automation_modes.py','game_navigation.py','character_profile.py','connection_settings.py','run_goal.py','recovery_watchdog.py','reward_options.py','app_updates.py']
START=r'''@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" goto setup
".venv\Scripts\python.exe" -c "import cv2,numpy,customtkinter,PIL" >nul 2>nul
if errorlevel 1 goto setup
start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0launcher.py"
exit /b 0
:setup
echo Lan dau: chay CAI_DAT.cmd de cai moi truong, sau do mo lai tool.
pause
'''
INSTALL=r'''@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -c "import sys; raise SystemExit(sys.version_info < (3,11))" >nul 2>nul
if errorlevel 1 goto python_missing
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if not exist ".venv\Scripts\python.exe" goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo.
echo Da cai xong. Mo VietGang SwordXStaff.cmd de vao app.
pause
exit /b 0
:python_missing
echo Can cai Python 3.11 tro len va chon Add Python to PATH.
echo Sau khi cai, dong cua so nay va mo lai CAI_DAT.cmd.
pause
exit /b 1
:failed
echo Cai dat chua thanh cong. Kiem tra ket noi mang va thong bao o tren.
pause
exit /b 1
'''
README=f'''VIETGANG SWORDXSTAFF v{VERSION} — BẮT ĐẦU Ở ĐÂY
Chạy Núi Cơ Thần · Khó hoặc Di Tích Cung Điện Biển · Thường / Khó trên Windows và LDPlayer 9.

CÀI LẦN ĐẦU
1. Giải nén TOÀN BỘ ZIP vào một thư mục riêng. Không chạy ngay trong ZIP.
2. Cài Python 3.11 trở lên, nhớ chọn Add Python to PATH:
   https://www.python.org/downloads/windows/
3. Nhấp đúp CAI_DAT.cmd một lần, đợi báo cài xong. Bước này cần mạng.

THIẾT LẬP LDPLAYER MỘT LẦN
4. Trong LDPlayer: Cài đặt → Mục khác → Debug ADB → Mở kết nối cục bộ.
   Bấm Lưu, khởi động lại LDPlayer khi được yêu cầu.
5. Cài đặt → Hiển thị → Ngang → 1600 × 900, DPI 240 → Lưu.
   Mở game, tự đăng nhập nhân vật và chọn tiếng Việt.
   Ảnh thiết bị 900 × 1600 là bình thường vì game chạy dọc.
   Xem HUONG_DAN.html nếu cần hình minh họa.

CHẠY HẰNG NGÀY
6. Nhấp đúp VietGang SwordXStaff.cmd.
7. Vào Kết nối LDPlayer → Kiểm tra kết nối. Nếu chưa tìm thấy ADB,
   chọn adb.exe trong thư mục cài LDPlayer rồi kiểm tra lại.
8. Vào Phụ bản hằng ngày, chọn ải và độ khó. Nhập số lượt hiện tại trong game và Đích muốn đạt,
   rồi bấm Đồng bộ lượt. Ví dụ hiện tại 14, đích 500: chạy thêm 486 lượt.
   Đích 0 = không giới hạn. Sau khi game reset tuần, đồng bộ lại mốc hiện tại.
9. Nếu chỉ chạy thành tích: bật Chạy nhanh và Bỏ qua nhận thưởng.
   Chạy nhanh bỏ Like. Bỏ nhận thưởng sẽ không nhận quà và không mua lượt Sao Mai.
10. Để game ở màn Nhà hoặc màn phụ bản, rồi bấm Bắt đầu.

TẠM DỪNG / TẮT
- Tạm dừng → Tiếp tục để nghỉ rồi chạy lại.
- Nghỉ sau lượt hiện tại: hoàn tất lượt rồi tạm dừng.
- Đóng dấu × sẽ dừng bot và lưu tiến độ. Thu nhỏ cửa sổ vẫn chạy.
- Lần sau mở đúng thư mục này để dùng tiếp dữ liệu cũ.
- Tự mua thêm 2 lượt Sao Mai là tùy chọn, mặc định tắt cho người mới.

CẬP NHẬT
- Vào Phiên bản & cập nhật. Khi guild có repo GitHub công khai, nhập
  tên-tài-khoản/tên-repo → Lưu repo & kiểm tra → Tải bản mới.
- Hoặc bấm Chọn ZIP đã tải… và chọn ZIP phát hành của tool.
- Dừng bot, bấm Cài gói & mở lại app. App sẽ đóng rồi mở lại; bấm Bắt đầu để chạy tiếp.
- Tiến độ, lịch sử, nhân vật và cài đặt được giữ. Bản cũ nằm ở _updates/backups.
- Không chọn gói Source code ZIP của GitHub để cập nhật.

NẾU KHÔNG CHẠY
- Không có Python: cài lại với Add Python to PATH, mở lại CAI_DAT.cmd.
- Không thấy thiết bị: mở LDPlayer, bật ADB cục bộ và khởi động lại khi cần.
- Nhận sai nút: kiểm tra tiếng Việt, 1600 × 900 và DPI 240.
- LDPlayer ngốn bộ nhớ sau khi treo lâu: dừng bot, tắt hẳn rồi mở lại LDPlayer.

Tool chạy trên máy, không cần tài khoản AI hoặc API key. Gói này không gồm
Python, LDPlayer, game, hay dữ liệu cá nhân của người tạo tool.
'''

PUBLISH=f'''PHÁT HÀNH VIETGANG SWORDXSTAFF — dành cho chủ tool

Bản hiện tại: v{VERSION}. Repo: https://github.com/{GITHUB_REPOSITORY}

LẦN ĐẦU
1. Repo công khai đã được tạo ở địa chỉ trên.
2. Giải nén gói Source và đưa các file bên trong lên mục Code của repo.
   Không đưa thư mục đang dùng cá nhân lên GitHub. File .gitignore đã loại
   tiến độ, nhân vật, log, máy ảo và thiết lập riêng.
3. Sửa GITHUB_REPOSITORY trong app_version.py thành tên-tài-khoản/tên-repo.
   Nếu anh em đã dùng v0.1.0, tăng VERSION lên 0.1.1 trước khi phát hành tiếp.
4. Để build bản Portable, dùng Python Windows x64 (đang kiểm tra với 3.14.7),
   chạy CAI_DAT.cmd một lần để cài thư viện cho môi trường phát triển.
   Sau đó chạy .venv\\Scripts\\python.exe build_portable.py.
5. Trên GitHub: Releases → Draft a new release → tag vX.Y.Z theo VERSION.
   Đính kèm bản -Portable.zip, bản .zip thường và SHA256SUMS.txt trong output.
   Chọn Set as latest release, rồi Publish release.
6. Gửi link Release cho guild. Member cũ chưa biết repo có thể nhập repo
   một lần trong app, hoặc cài từ ZIP để nhận cấu hình repo được đóng gói.

LẦN SAU
1. Sửa code; tăng VERSION trong app_version.py, ví dụ 0.1.0 → 0.1.1.
2. Kiểm tra rồi chạy .venv\\Scripts\\python.exe build_portable.py.
3. Tạo Release v0.1.1, đính kèm ZIP đúng phiên bản và SHA256SUMS.txt mới.
4. Member vào Phiên bản & cập nhật → kiểm tra → tải → dừng bot → cài.
   Không cần cài lại Python; dữ liệu riêng được giữ nguyên.

QUY ƯỚC
- Tên file giữ đúng do bộ build tạo ra. Bản -Portable.zip dành cho người mới;
  bản .zip thường dành cho cập nhật các bản cũ đã cài Python.
- Tag GitHub và VERSION phải khớp. Không dùng pre-release cho bản chính thức.
- Gói Source dành cho chủ tool sửa code, không phải gói cập nhật.
- Updater hiện dành cho repo PUBLIC, không lưu token GitHub.
- Nếu thay requirements.txt, trình cập nhật sẽ cài thư viện mới trước khi thay code.
- App chỉ kiểm tra/tải khi người dùng bấm nút; không âm thầm cập nhật.

Hướng dẫn GitHub chính thức:
https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository
'''

GITIGNORE='''/.venv/
**/__pycache__/
*.pyc
*.log
*.flag
*.lock
*.pid
/character*.png
/character.json
/connection.json
/connection-status.json
/daily_rewards.json
/reward_options.json
/run_goal.json
/rounds.jsonl
/calibration.jsonl
/settings.json
/status.json
/app/progress.json
/update_settings.json
/update_result.json
/_updates/
/backups/
/debug/
/app/debug/
/output/
/_runtime/
/.portable_cache/
'''

def build(output=OUTPUT):
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    prefix='VietGang SwordXStaff/'
    files={name:(ROOT/name).read_bytes() for name in ROOT_FILES}
    files.update({'app/'+name:(ROOT/'app'/name).read_bytes() for name in APP_FILES})
    files['app/templates/meta.json']=(ROOT/'app/templates/meta.json').read_bytes()
    for path in sorted((ROOT/'app'/'templates').glob('*.png')):
        files['app/templates/'+path.name]=path.read_bytes()
    for path in sorted((ROOT/'assets').iterdir()):
        if path.is_file() and (path.name.startswith(('logo','guide-')) or path.name=='app.ico'):
            files['assets/'+path.name]=path.read_bytes()
    for name,body in (('VietGang SwordXStaff.cmd',START),('CAI_DAT.cmd',INSTALL)):
        files[name]=body.replace('\n','\r\n').encode('utf-8')
    for name,body in (('README.txt',README),('BAT_DAU_O_DAY.txt',README),
                      ('PHIEN_BAN.txt','v'+VERSION+'\n'),
                      ('CHANGELOG.txt','v'+VERSION+'\nSửa tự chạy lại Cung Điện Biển Thường / Khó sau khi hoàn thành: nhận diện thẻ ải ở vị trí cuộn, vào đúng Nhật Ký thay vì quay về Nhà, giữ đúng độ khó khi ghép lại. Chặn đếm trùng lượt do hình chuyển cảnh sau kết quả. Giữ tiến độ và thiết lập cũ.\n')):
        files[name]=body.replace('\n','\r\n').encode('utf-8-sig')
    manifest=dict(format=1,version=VERSION,files={name:hashlib.sha256(body).hexdigest() for name,body in files.items()})
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as archive:
        for name,body in files.items():archive.writestr(prefix+name,body)
        archive.writestr(prefix+'release-manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    return output


def release_artifacts(output_directory=None):
    archive=build(Path(output_directory)/OUTPUT.name if output_directory else OUTPUT)
    out=archive.parent
    (out/'VietGang-Huong-dan-nhanh.txt').write_text(README,encoding='utf-8-sig')
    (out/'VietGang-Phat-hanh-GitHub.txt').write_text(PUBLISH,encoding='utf-8-sig')
    source=out/f'VietGang-SwordXStaff-Source-v{VERSION}.zip'
    with zipfile.ZipFile(archive) as original,zipfile.ZipFile(source,'w',zipfile.ZIP_DEFLATED) as target:
        for item in original.infolist():target.writestr(item,original.read(item.filename))
        for name in ('build_guild_package.py','build_portable.py','make_guide.py'):
            target.write(ROOT/name,'VietGang SwordXStaff/'+name)
        target.writestr('VietGang SwordXStaff/PHAT_HANH_GITHUB.txt',PUBLISH.encode('utf-8-sig'))
        target.writestr('VietGang SwordXStaff/.gitignore',GITIGNORE)
    checks=''.join(hashlib.sha256(path.read_bytes()).hexdigest()+'  '+path.name+'\n' for path in (archive,source))
    (out/'SHA256SUMS.txt').write_text(checks,encoding='utf-8')
    shutil.copy2(archive,out/'VietGang-SwordXStaff-Guild.zip')
    return archive,source

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--output-dir',type=Path)
    args=parser.parse_args()
    for path in release_artifacts(args.output_dir):print(f'{path} ({path.stat().st_size:,} bytes)')
