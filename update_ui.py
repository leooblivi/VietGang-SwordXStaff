"""Dashboard controls for optional, user-triggered application updates."""
import json
import subprocess
import sys
import threading
from pathlib import Path
from tkinter import filedialog
from app_version import VERSION, GITHUB_REPOSITORY
from python_runtime import bundled_directory
from app_updates import (UpdateSettings, check_latest, download_release, stage_bundle,
                         safe_destination, verify_bundle, MANIFEST)

ROOT=Path(__file__).resolve().parent


class UpdateActions:
    def build_updates(self):
        self.update_settings=UpdateSettings(ROOT,GITHUB_REPOSITORY)
        self.update_busy=False;self.update_release=None;self.update_payload=None
        page=self.pages['updates']
        card=self.card(page);card.grid(row=0,column=0,sticky='ew',pady=(0,14));card.grid_columnconfigure(0,weight=1)
        self.label(card,'Phiên bản đang dùng: v'+VERSION,21,bold=True).pack(anchor='w',padx=20,pady=(18,9))
        self.label(card,'Kiểm tra bản mới trên GitHub Releases hoặc chọn file ZIP tải về.',13,'#A4B0C2',wraplength=610).pack(anchor='w',padx=20,pady=(0,18))
        form=self.card(page);form.grid(row=1,column=0,sticky='ew',pady=(0,14))
        self.label(form,'Repo GitHub công khai',13,bold=True).pack(anchor='w',padx=20,pady=(18,7))
        import customtkinter as ctk
        self.repo_entry=ctk.CTkEntry(form,placeholder_text='tên-tài-khoản/tên-repo',width=550,height=36)
        self.repo_entry.pack(anchor='w',padx=20,pady=(0,12));self.repo_entry.insert(0,self.update_settings.read())
        self.check_update_button=self.button(form,'Lưu repo & kiểm tra',self.check_for_updates,width=180)
        self.check_update_button.pack(anchor='w',padx=20,pady=(0,18))
        self.update_note=self.label(page,'Chưa có repo? Để trống và dùng Chọn ZIP khi nhận được bản mới.',13,'#A4B0C2',wraplength=610)
        self.update_note.grid(row=2,column=0,sticky='w',pady=(0,14))
        controls=self.card(page);controls.grid(row=3,column=0,sticky='ew',pady=(0,14))
        self.download_update_button=self.button(controls,'Tải bản mới',self.download_update,width=145)
        self.download_update_button.pack(anchor='w',padx=20,pady=(18,8))
        self.choose_update_button=self.button(controls,'Chọn ZIP đã tải…',self.choose_update,secondary=True,width=180)
        self.choose_update_button.pack(anchor='w',padx=20,pady=(0,8))
        self.install_update_button=self.button(controls,'Cài gói & mở lại app',self.install_update,width=210)
        self.install_update_button.pack(anchor='w',padx=20,pady=(0,16))
        self.label(controls,'Dừng bot trước khi cài. App sẽ đóng rồi tự mở lại; bấm Bắt đầu để chạy tiếp.\nTiến độ, nhân vật và thiết lập được giữ. Bản cũ được sao lưu trong _updates/backups.',12,'#A4B0C2',wraplength=610).pack(anchor='w',padx=20,pady=(0,18))
        try:
            result=json.loads((ROOT/'update_result.json').read_text(encoding='utf-8'))
            message=('Lần cập nhật gần nhất: thành công v'+result['version']) if result.get('ok') else ('Lần cập nhật trước chưa thành công: '+result.get('error',''))
            self.update_note.configure(text=message)
        except (OSError,ValueError,KeyError):pass

    def update_work(self,action,work):
        self.update_busy=True
        self.update_note.configure(text='Đang xử lý, vui lòng chờ…',text_color='#A4B0C2')
        def run():
            try:self.events.put(('update',dict(ok=True,value=work()),action))
            except Exception as error:self.events.put(('update',dict(ok=False,error=str(error)),action))
        threading.Thread(target=run,daemon=True).start()
        self.refresh(schedule=False)

    def check_for_updates(self):
        if self.update_busy:return
        try:repository=self.update_settings.save(self.repo_entry.get())
        except (OSError,ValueError) as error:
            self.update_note.configure(text=str(error),text_color='#EEB86C');return
        if not repository:
            self.update_note.configure(text='Chưa có repo. Khi tạo xong, nhập tên-tài-khoản/tên-repo vào ô trên.',text_color='#EEB86C');return
        portable=bundled_directory(ROOT) is not None
        self.update_work('checked',lambda:check_latest(repository,VERSION,portable=portable))

    def download_update(self):
        if self.update_busy or not self.update_release:return
        release=self.update_release
        def work():
            destination=safe_destination(ROOT,'_updates/downloads/'+release['name'])
            archive=download_release(release,destination)
            return str(stage_bundle(archive,ROOT,VERSION))
        self.update_work('staged',work)

    def choose_update(self):
        if self.update_busy:return
        archive=filedialog.askopenfilename(parent=self.root,title='Chọn ZIP phát hành VietGang',filetypes=[('VietGang ZIP','*.zip')])
        if archive:self.update_work('staged',lambda:str(stage_bundle(archive,ROOT,VERSION)))

    def update_event(self,data,action):
        self.update_busy=False
        if not data['ok']:
            self.update_note.configure(text=data['error'],text_color='#EEB86C');return
        if action=='checked':
            self.update_release=data['value']
            message=('Có bản mới v'+self.update_release['version']+'. Bấm Tải bản mới.') if self.update_release['newer'] else 'Đang dùng phiên bản mới nhất đã phát hành.'
        else:
            self.update_payload=Path(data['value'])
            manifest=json.loads((self.update_payload/MANIFEST).read_text(encoding='utf-8'))
            message='Gói v%s đã kiểm tra xong. Dừng bot, rồi bấm Cài gói & mở lại app.' % manifest['version']
        self.update_note.configure(text=message,text_color='#79D8B6')

    def update_controls(self,running):
        self.check_update_button.configure(state='disabled' if self.update_busy else 'normal')
        self.repo_entry.configure(state='disabled' if self.update_busy else 'normal')
        self.choose_update_button.configure(state='disabled' if self.update_busy else 'normal')
        self.download_update_button.configure(state='normal' if self.update_release and self.update_release.get('newer') and not self.update_busy else 'disabled')
        self.install_update_button.configure(state='normal' if self.update_payload and not running and not self.update_busy else 'disabled')

    def install_update(self):
        if self.update_busy or not self.update_payload:return
        if self.manager and self.manager.is_running():
            self.update_note.configure(text='Dừng bot trước khi cài cập nhật.',text_color='#EEB86C');return
        helper=self.update_payload/'update_helper.py'
        if not helper.is_file():
            self.update_note.configure(text='Gói thiếu trình cài cập nhật.',text_color='#EEB86C');return
        subprocess.Popen([sys.executable,str(helper),'--root',str(ROOT),'--stage',str(self.update_payload)],
                         cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW)
        self.closing=True
        self.root.destroy()
