"""Explicit GitHub release checks and data-preserving ZIP updates."""
import hashlib
import json
import os
import re
import shutil
import stat
import time
import uuid
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

MAX_DOWNLOAD = 250 * 1024 * 1024
MAX_UNPACKED = 800 * 1024 * 1024
PREFIX = 'VietGang SwordXStaff/'
MANIFEST = 'release-manifest.json'


def version_tuple(value):
    match = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)', str(value))
    if not match:
        raise ValueError('Phiên bản phải có dạng 0.1.0 hoặc v0.1.0.')
    return tuple(map(int, match.groups()))


def repository_name(value):
    value = value.strip()
    if not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?/[A-Za-z0-9_.-]+', value):
        raise ValueError('Nhập repo dạng tên-tài-khoản/tên-repo, không nhập link.')
    if value.split('/')[1] in ('.','..'):
        raise ValueError('Tên repo không hợp lệ.')
    return value


class UpdateSettings:
    def __init__(self, directory, default_repository=''):
        self.path = Path(directory) / 'update_settings.json'
        self.default_repository = default_repository

    def read(self):
        try:
            value = json.loads(self.path.read_text(encoding='utf-8')).get('repository', '')
        except (OSError, ValueError, AttributeError):
            value = ''
        return value or self.default_repository

    def save(self, value):
        value = repository_name(value) if value.strip() else ''
        temporary = self.path.with_suffix('.tmp')
        temporary.write_text(json.dumps({'repository': value}), encoding='utf-8')
        temporary.replace(self.path)
        return value


def github_asset_url(url, repository, tag=None):
    parsed = urlparse(url)
    expected = '/' + repository + '/releases/download/'
    if tag:
        expected += tag + '/'
    if parsed.scheme != 'https' or parsed.hostname != 'github.com' or not parsed.path.startswith(expected):
        raise ValueError('Gói tải xuống không thuộc GitHub Releases của repo đã chọn.')
    return url


def read_url(url, limit=MAX_DOWNLOAD):
    request = Request(url, headers={'User-Agent': 'VietGang-SwordXStaff-Updater',
                                   'Accept': 'application/vnd.github+json'})
    try:
        with urlopen(request, timeout=30) as response:
            if urlparse(response.url).scheme!='https':
                raise ValueError('Không tải cập nhật qua kết nối không bảo mật.')
            data = response.read(limit + 1)
    except HTTPError as error:
        if error.code == 404:
            raise RuntimeError('Chưa có bản Release công khai hoặc repo chưa đúng.') from error
        if error.code in (403, 429):
            raise RuntimeError('GitHub đang giới hạn lượt kiểm tra. Thử lại sau.') from error
        raise RuntimeError('GitHub trả lỗi HTTP %d.' % error.code) from error
    except (URLError, TimeoutError) as error:
        raise RuntimeError('Không kết nối được GitHub. Kiểm tra mạng rồi thử lại.') from error
    if len(data) > limit:
        raise ValueError('Gói tải xuống vượt kích thước cho phép.')
    return data


def check_latest(repository, current_version, portable=False):
    repository = repository_name(repository)
    release = json.loads(read_url('https://api.github.com/repos/%s/releases/latest' % repository, 1024 * 1024))
    tag = release.get('tag_name', '')
    latest = version_tuple(tag)
    if release.get('draft') or release.get('prerelease'):
        raise ValueError('Chỉ hỗ trợ Release chính thức.')
    newer = latest > version_tuple(current_version)
    name = 'VietGang-SwordXStaff-v%s.zip' % '.'.join(map(str, latest))
    if portable:
        name='VietGang-SwordXStaff-v%s-Portable.zip' % '.'.join(map(str,latest))
    asset = next((a for a in release.get('assets', []) if a.get('name') == name), None)
    if newer and asset is None:
        raise ValueError('Release mới chưa đính kèm đúng file ' + name)
    if asset:
        github_asset_url(asset['browser_download_url'], repository, tag)
    sums = next((a for a in release.get('assets', []) if a.get('name') == 'SHA256SUMS.txt'), None)
    return dict(newer=newer, version='.'.join(map(str, latest)), tag=tag, repository=repository,
                name=name, asset=asset, checksum_asset=sums)


def download_release(release, destination):
    asset = release['asset']
    url = github_asset_url(asset['browser_download_url'], release['repository'], release['tag'])
    digest = asset.get('digest') or ''
    if re.fullmatch(r'sha256:[0-9a-fA-F]{64}', digest):
        expected = digest[7:].lower()
    else:
        sums = release.get('checksum_asset')
        if not sums:
            raise ValueError('Release thiếu SHA256SUMS.txt; chưa thể kiểm tra gói tải về.')
        sums_url = github_asset_url(sums['browser_download_url'], release['repository'], release['tag'])
        lines = read_url(sums_url, 128 * 1024).decode('utf-8-sig').splitlines()
        expected = next((line.split()[0].lower() for line in lines
                         if len(line.split()) == 2 and line.split()[1].lstrip('*') == release['name']), '')
        if not re.fullmatch(r'[a-f0-9]{64}', expected):
            raise ValueError('Không tìm thấy mã kiểm tra đúng file ZIP trong SHA256SUMS.txt.')
    data = read_url(url)
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError('Mã kiểm tra ZIP không khớp. Hãy tải lại.')
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    manifest = verify_bundle(destination)
    if version_tuple(manifest['version']) != version_tuple(release['version']):
        raise ValueError('Phiên bản trong ZIP khác phiên bản Release.')
    return destination


def allowed_file(name):
    # Personal settings/progress never appear in this list, even if supplied
    # by a malformed manifest. Backslashes, ADS, traversal and aliases are denied.
    path = PurePosixPath(name)
    if not name or '\\' in name or ':' in name or path.is_absolute() or '..' in path.parts or '.' in path.parts:
        return False
    if path.as_posix() != name or any(part.endswith((' ', '.')) for part in path.parts):
        return False
    reserved={'CON','PRN','AUX','NUL'}|{'COM'+str(n) for n in range(1,10)}|{'LPT'+str(n) for n in range(1,10)}
    if any(part.split('.')[0].upper() in reserved for part in path.parts):
        return False
    if len(path.parts) == 1:
        return (path.suffix == '.py' or name in {
            'requirements.txt', 'HUONG_DAN.html', 'README.txt', 'BAT_DAU_O_DAY.txt',
            'VietGang SwordXStaff.cmd', 'CAI_DAT.cmd', 'MO_VIETGANG.cmd',
            'runtime_path.txt', 'PHIEN_BAN.txt', 'CHANGELOG.txt'})
    if len(path.parts)>=3 and path.parts[0]=='_runtime':
        return bool(re.fullmatch(r'python-[0-9.]+-[a-f0-9]{12}',path.parts[1]))
    if len(path.parts) == 2 and path.parts[0] == 'app':
        return path.suffix == '.py' or name == 'app/read_screen.ps1'
    if len(path.parts) == 3 and path.parts[:2] == ('app', 'templates'):
        return path.suffix == '.png' or path.name == 'meta.json'
    if len(path.parts) == 2 and path.parts[0] == 'assets':
        return path.name == 'app.ico' or (path.name.startswith(('logo', 'guide-')) and path.suffix in {'.png', '.svg'})
    return False


def verify_bundle(archive_path):
    with zipfile.ZipFile(archive_path) as archive:
        infos = [info for info in archive.infolist() if not info.is_dir()]
        if len(infos) > 15000 or sum(info.file_size for info in infos) > MAX_UNPACKED:
            raise ValueError('Nội dung ZIP quá lớn.')
        names = [info.filename for info in infos]
        if len({name.casefold() for name in names}) != len(names):
            raise ValueError('ZIP có tên file trùng nhau.')
        if PREFIX + MANIFEST not in names:
            raise ValueError('Hãy chọn gói phát hành của tool, không dùng Source code ZIP của GitHub.')
        manifest = json.loads(archive.read(PREFIX + MANIFEST))
        if manifest.get('format') != 1:
            raise ValueError('Định dạng gói cập nhật chưa được hỗ trợ.')
        version_tuple(manifest.get('version'))
        files = manifest.get('files')
        if not isinstance(files, dict) or not files or not {'launcher.py', 'app_version.py', 'requirements.txt'} <= set(files):
            raise ValueError('Gói thiếu file chương trình bắt buộc.')
        if set(names) != {PREFIX + name for name in files} | {PREFIX + MANIFEST}:
            raise ValueError('Nội dung ZIP khác danh sách file phát hành.')
        for info in infos:
            if stat.S_ISLNK(info.external_attr >> 16):
                raise ValueError('Không hỗ trợ symlink trong gói cập nhật.')
        for name, digest in files.items():
            if not allowed_file(name):
                raise ValueError('Gói cố thay file ngoài chương trình: ' + name)
            if hashlib.sha256(archive.read(PREFIX + name)).hexdigest() != digest:
                raise ValueError('File trong ZIP bị lỗi: ' + name)
    return manifest


def stage_bundle(archive_path, directory, current_version):
    manifest = verify_bundle(archive_path)
    if version_tuple(manifest['version']) <= version_tuple(current_version):
        raise ValueError('Gói này không mới hơn phiên bản đang dùng.')
    stage = Path(directory) / '_updates' / ('job-' + uuid.uuid4().hex) / 'payload'
    if not stage.resolve().is_relative_to(Path(directory).resolve()):
        raise ValueError('Thư mục cập nhật nằm ngoài thư mục tool.')
    stage.mkdir(parents=True)
    with zipfile.ZipFile(archive_path) as archive:
        for name in manifest['files']:
            destination = stage.joinpath(*PurePosixPath(name).parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(archive.read(PREFIX + name))
    (stage / MANIFEST).write_text(json.dumps(manifest), encoding='utf-8')
    return stage


def safe_destination(root, name):
    root = Path(root).resolve()
    destination = root.joinpath(*PurePosixPath(name).parts)
    if not destination.resolve().is_relative_to(root):
        raise ValueError('Đường dẫn cập nhật nằm ngoài thư mục tool.')
    return destination


def apply_stage(stage, root):
    stage, root = Path(stage).resolve(), Path(root).resolve()
    manifest = json.loads((stage / MANIFEST).read_text(encoding='utf-8'))
    files = manifest['files']
    # Validate every staged byte before the first modification.
    for name, digest in files.items():
        if not allowed_file(name):
            raise ValueError('File cập nhật không hợp lệ: ' + name)
        safe_destination(root, name)
        if hashlib.sha256(safe_destination(stage, name).read_bytes()).hexdigest() != digest:
            raise ValueError('File chờ cập nhật bị thay đổi: ' + name)
    backup = root / '_updates' / 'backups' / ('before-' + str(time.time_ns()))
    if not backup.resolve().is_relative_to(root):
        raise ValueError('Thư mục sao lưu nằm ngoài thư mục tool.')
    backup.mkdir(parents=True)
    installed = []
    try:
        ordered=[name for name in files if name!='runtime_path.txt']
        if 'runtime_path.txt' in files:ordered.append('runtime_path.txt')
        for name in ordered+[MANIFEST]:
            destination = safe_destination(root, name)
            if name in files and destination.is_file() and hashlib.sha256(destination.read_bytes()).hexdigest()==files[name]:
                continue
            previous = backup.joinpath(*PurePosixPath(name).parts)
            existed = destination.exists()
            if existed:
                previous.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(destination, previous)
            installed.append((destination, previous, existed))
            destination.parent.mkdir(parents=True, exist_ok=True)
            temporary = safe_destination(root,name+'.update-tmp')
            temporary.write_bytes(safe_destination(stage, name).read_bytes())
            os.replace(temporary, destination)
    except Exception:
        for destination, previous, existed in reversed(installed):
            if existed:
                shutil.copy2(previous, destination)
            else:
                destination.unlink(missing_ok=True)
        raise
    return manifest['version'], backup
