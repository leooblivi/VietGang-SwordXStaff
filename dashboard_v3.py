"""Guild toolkit shell: home, one game tool, connection setup and onboarding."""
import json
import os
import queue
import sys
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog
import customtkinter as ctk
from PIL import Image
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'app'))
from automation_modes import APP_NAME,MODES,selected_mode,save_mode
from connection_settings import ConnectionSettings
from daily_rewards import DailyRewards,game_day
from round_history import RoundHistory,format_duration
from run_goal import RunGoal
from reward_options import RewardOptions
from dashboard_actions import DashboardActions
from user_guide import SECTIONS,FAQ
from app_version import VERSION
from update_ui import UpdateActions

BG='#0C1420'; WHITE='#F6EDD9'; INK='#F6EDD9'; MUTED='#A4B0C2'; LINE='#2D3B50'
TEAL='#E6C16B'; TEAL_HOVER='#F0D68E'; SOFT='#243247'; NAV='#101B2C'; AMBER='#EEB86C'
PANEL='#162235'
STATES={'game_home':'Màn Nhà → Nhật Ký','root_page':'Về Nhà → Nhật Ký','activity_hub':'Nhật Ký → PB Hàng Ngày',
        'daily_gifts':'Về danh sách phụ bản','menu':'Chọn phụ bản','menu_other':'Đang tìm phụ bản',
        'lobby':'Sảnh phụ bản','matching':'Đang ghép đội','accept':'Chấp nhận đội','prep':'Chuẩn bị',
        'prep_wait':'Chờ đồng đội','mapvote':'Chọn bản đồ','combat':'Đang đánh','loading':'Đang tải',
        'result':'Like và xử lý kết quả','reward_confirm':'Xác nhận nhận thưởng',
        'reward_warning':'Quay lại nhận thưởng','unknown':'Đang nhận diện màn hình','profile':'Đóng bảng nhân vật'}

def read_json(path):
    try:return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError,ValueError):return {}

class Dashboard(DashboardActions,UpdateActions):
    def label(self,parent,text='',size=13,color=INK,bold=False,**kwargs):
        return ctk.CTkLabel(parent,text=text,text_color=color,font=ctk.CTkFont('Segoe UI',size,weight='bold' if bold else 'normal'),anchor='w',justify='left',**kwargs)

    def card(self,parent,**kwargs):
        return ctk.CTkFrame(parent,fg_color=PANEL,corner_radius=14,border_width=1,border_color=LINE,**kwargs)

    def button(self,parent,text,command,secondary=False,**kwargs):
        height=kwargs.pop('height',38)
        return ctk.CTkButton(parent,text=text,command=command,height=height,corner_radius=9,
             fg_color=SOFT if secondary else TEAL,hover_color='#34455F' if secondary else TEAL_HOVER,
             text_color=INK if secondary else '#15202E',text_color_disabled='#667489',
             font=ctk.CTkFont('Segoe UI',13,weight='bold'),**kwargs)

    def __init__(self,root,manager=None):
        self.root,self.manager,self.closing=root,manager,False
        self.notice_until=0;self.pending=None;self.page='home';self.events=queue.Queue();self.checking=False
        self.history=RoundHistory(ROOT);self.history_signature=None;self.profile_signature=None
        self.connection=ConnectionSettings(ROOT);self.images=[]
        self.goal=RunGoal(ROOT)
        self.reward_options=RewardOptions(ROOT)
        root.title(APP_NAME);root.geometry('1160x820');root.minsize(1040,760)
        root.configure(fg_color=BG);root.protocol('WM_DELETE_WINDOW',self.close)
        root.grid_columnconfigure(1,weight=1);root.grid_rowconfigure(0,weight=1)
        icon=ROOT/'assets'/'app.ico'
        if icon.exists():root.after(300,lambda:root.iconbitmap(str(icon)))
        self.logo=self.image('logo-128.png',(54,54));self.logo_small=self.image('logo-64.png',(36,36))
        sidebar=ctk.CTkFrame(root,width=190,corner_radius=0,fg_color=NAV)
        sidebar.grid(row=0,column=0,sticky='nsew');sidebar.grid_propagate(False)
        ctk.CTkLabel(sidebar,text='',image=self.logo).pack(anchor='w',padx=24,pady=(24,9))
        self.label(sidebar,'VietGang',22,WHITE,True).pack(anchor='w',padx=24)
        self.label(sidebar,'SwordXStaff',12,TEAL).pack(anchor='w',padx=24,pady=(0,27))
        self.nav={}
        for key,text in (('home','Trang chủ'),('dungeon','Phụ bản hằng ngày'),('setup','Kết nối LDPlayer'),('guide','Hướng dẫn'),('updates','Phiên bản & cập nhật')):
            btn=ctk.CTkButton(sidebar,text=text,command=lambda k=key:self.show_page(k),anchor='w',height=46,
                 corner_radius=10,fg_color='transparent',hover_color='#233C54',text_color='#C1D0DF',font=ctk.CTkFont('Segoe UI',13))
            btn.pack(fill='x',padx=14,pady=3);self.nav[key]=btn
        self.label(sidebar,'GUILD TOOLKIT',10,'#7891AA',True).pack(side='bottom',anchor='w',padx=24,pady=24)

        main=ctk.CTkFrame(root,corner_radius=0,fg_color=BG)
        self.main=main
        main.grid(row=0,column=1,sticky='nsew');main.grid_columnconfigure(0,weight=1);main.grid_rowconfigure(1,weight=1)
        header=ctk.CTkFrame(main,fg_color='transparent',height=75)
        header.grid(row=0,column=0,sticky='ew',padx=28,pady=(20,9));header.grid_columnconfigure(0,weight=1)
        self.page_title=self.label(header,'Trang chủ',25,bold=True)
        self.page_title.grid(row=0,column=0,sticky='w')
        self.page_subtitle=self.label(header,'Các công cụ của guild, trong một app.',12,MUTED)
        self.page_subtitle.grid(row=1,column=0,sticky='w',pady=(3,0))
        account=ctk.CTkFrame(header,fg_color='transparent')
        account.grid(row=0,column=1,rowspan=2,sticky='e',padx=(15,0))
        self.avatar=ctk.CTkLabel(account,text='',image=self.logo_small,width=40,height=40)
        self.avatar.grid(row=0,column=0,rowspan=2,padx=(0,9))
        self.character_name=self.label(account,'Member',13,bold=True)
        self.character_name.grid(row=0,column=1,sticky='w')
        self.character_detail=self.label(account,'Chưa quét nhân vật',11,MUTED)
        self.character_detail.grid(row=1,column=1,sticky='w')
        holder=ctk.CTkFrame(main,fg_color='transparent')
        holder.grid(row=1,column=0,sticky='nsew',padx=28,pady=(5,10));holder.grid_rowconfigure(0,weight=1);holder.grid_columnconfigure(0,weight=1)
        self.pages={}
        for key in ('home','dungeon','setup','guide','updates'):
            frame=ctk.CTkScrollableFrame(holder,fg_color=BG,corner_radius=0,scrollbar_button_color='#35445C',scrollbar_button_hover_color='#526683')
            frame.grid(row=0,column=0,sticky='nsew');frame.grid_columnconfigure(0,weight=1);self.pages[key]=frame
        self.build_home();self.build_dungeon();self.build_setup();self.build_guide();self.build_updates()
        footer=ctk.CTkFrame(main,fg_color='transparent')
        footer.grid(row=3,column=0,sticky='ew',padx=31,pady=(0,13))
        self.label(footer,'Chạy trên máy · Đóng app sẽ dừng công cụ',11,MUTED).pack(side='left')
        self.label(footer,'VietGang · v'+VERSION,11,MUTED).pack(side='right')
        self.show_page('home');self.refresh()

    def image(self,name,size):
        path=ROOT/'assets'/name
        picture=ctk.CTkImage(Image.open(path),size=size)
        self.images.append(picture);return picture

    def build_home(self):
        page=self.pages['home']
        hero=ctk.CTkFrame(page,fg_color='#E4F1EE',corner_radius=17)
        hero.grid(row=0,column=0,sticky='ew',pady=(0,18));hero.grid_columnconfigure(0,weight=1)
        self.label(hero,'Ít thao tác hơn. Chơi cùng guild.',25,bold=True,wraplength=570).grid(row=0,column=0,sticky='w',padx=24,pady=(22,7))
        self.label(hero,'Chọn một công cụ khi cần. Mở app chưa chạy bot.',13,'#55796F').grid(row=1,column=0,sticky='w',padx=24,pady=(0,23))
        self.label(page,'Bộ công cụ',17,bold=True).grid(row=1,column=0,sticky='w',pady=(0,11))
        tool=self.card(page);tool.grid(row=2,column=0,sticky='ew',pady=(0,13));tool.grid_columnconfigure(0,weight=1)
        self.label(tool,'PHỤ BẢN HẰNG NGÀY',10,TEAL,True).grid(row=0,column=0,sticky='w',padx=21,pady=(19,6))
        self.label(tool,'Chạy ải tự động',21,bold=True).grid(row=1,column=0,sticky='w',padx=21)
        self.label(tool,'Núi Cơ Thần · Khó\nDi Tích Cung Điện Biển · Thường / Khó',13,MUTED).grid(row=2,column=0,sticky='w',padx=21,pady=(6,17))
        self.button(tool,'Mở công cụ  →',lambda:self.show_page('dungeon'),width=155).grid(row=1,column=1,rowspan=2,padx=21)
        utilities=ctk.CTkFrame(page,fg_color='transparent');utilities.grid(row=3,column=0,sticky='ew',pady=(0,14));utilities.grid_columnconfigure((0,1),weight=1)
        for col,title,description,action in ((0,'Hồ sơ nhân vật','Quét ở màn Nhà hoặc kết quả.',self.request_scan),(1,'Chẩn đoán LDPlayer','Kiểm tra ADB và màn hình.',lambda:self.show_page('setup'))):
            card=self.card(utilities);card.grid(row=0,column=col,sticky='nsew',padx=(0,7) if col==0 else (7,0))
            self.label(card,title,15,bold=True).pack(anchor='w',padx=18,pady=(17,4))
            self.label(card,description,12,MUTED).pack(anchor='w',padx=18)
            self.button(card,'Mở  →',action,secondary=True,width=100,height=31).pack(anchor='w',padx=18,pady=(12,17))
        self.home_summary=self.label(page,'',12,MUTED)
        self.home_summary.grid(row=4,column=0,sticky='w',pady=(3,10))
        onboard=self.card(page);onboard.grid(row=5,column=0,sticky='ew');onboard.grid_columnconfigure(0,weight=1)
        self.label(onboard,'Member mới? Thiết lập lần đầu trong vài bước.',13,bold=True).grid(row=0,column=0,sticky='w',padx=18,pady=17)
        self.button(onboard,'Xem hướng dẫn',lambda:self.show_page('guide'),secondary=True,width=130,height=33).grid(row=0,column=1,padx=17,pady=15)

    def build_dungeon(self):
        page=self.pages['dungeon']
        card=self.card(page);card.grid(row=0,column=0,sticky='ew',pady=(0,13));card.grid_columnconfigure(0,weight=1)
        self.label(card,'Phó bản',12,MUTED).grid(row=0,column=0,sticky='w',padx=20,pady=(17,6))
        self.mode_choice=tk.StringVar(value=selected_mode(ROOT)['label'])
        self.mode_combo=ctk.CTkOptionMenu(card,values=[m['label'] for m in MODES.values() if m['enabled']],variable=self.mode_choice,
              command=self.change_mode,fg_color='#EDF2F8',button_color='#DDE7F1',button_hover_color='#CDDCEB',text_color=INK,dropdown_text_color=INK,dropdown_fg_color=WHITE,height=36,width=365)
        self.mode_combo.grid(row=1,column=0,sticky='w',padx=20,pady=(0,10))
        self.status=self.label(card,'Chưa chạy',12,TEAL,True)
        self.status.grid(row=0,column=1,sticky='e',padx=20,pady=(17,6))
        self.detail=self.label(card,'Bắt đầu từ màn Nhà hoặc màn phụ bản.',12,MUTED,wraplength=610)
        self.detail.grid(row=2,column=0,columnspan=2,sticky='w',padx=20,pady=(0,14))
        self.run_features=self.label(card,'4 vị trí Like   ·   Tự nhận thưởng   ·   Tự phục hồi màn kẹt',11,MUTED)
        self.run_features.grid(row=3,column=0,columnspan=2,sticky='w',padx=20,pady=(0,16))
        controls=ctk.CTkFrame(card,fg_color='transparent');controls.grid(row=4,column=0,columnspan=2,sticky='w',padx=20,pady=(0,14))
        self.resume=self.button(controls,'Bắt đầu',self.run_tool,width=150)
        self.resume.pack(side='left',padx=(0,9))
        self.pause=self.button(controls,'Tạm dừng',lambda:self.command(True),secondary=True,width=125)
        self.pause.pack(side='left',padx=(0,9))
        self.stop_button=ctk.CTkButton(controls,text='Dừng',command=self.stop_tool,width=84,height=38,fg_color=WHITE,hover_color='#FBE8E8',text_color='#AE5555',border_width=1,border_color=LINE,corner_radius=9)
        self.stop_button.pack(side='left')
        self.after_round=tk.BooleanVar(value=(ROOT/'pause-after-round.flag').exists())
        ctk.CTkCheckBox(card,text='Nghỉ sau lượt hiện tại',variable=self.after_round,command=self.set_after_round,checkbox_width=18,checkbox_height=18,font=ctk.CTkFont('Segoe UI',12),text_color=MUTED,fg_color=TEAL).grid(row=5,column=0,columnspan=2,sticky='w',padx=20,pady=(0,17))
        goal=self.card(page);goal.grid(row=1,column=0,sticky='ew',pady=(0,13));goal.grid_columnconfigure(0,weight=1)
        self.goal_value=self.label(goal,'Mục tiêu',20,bold=True)
        self.goal_value.grid(row=0,column=0,sticky='w',padx=20,pady=(16,4))
        self.goal_remaining=self.label(goal,'',12,TEAL,True)
        self.goal_remaining.grid(row=0,column=1,sticky='e',padx=20,pady=(16,4))
        self.goal_bar=ctk.CTkProgressBar(goal,height=8,progress_color=TEAL,fg_color=LINE)
        self.goal_bar.grid(row=1,column=0,columnspan=2,sticky='ew',padx=20,pady=(6,9));self.goal_bar.set(0)
        self.goal_milestone=self.label(goal,'',12,MUTED,wraplength=610)
        self.goal_milestone.grid(row=2,column=0,columnspan=2,sticky='w',padx=20,pady=(0,10))
        options=ctk.CTkFrame(goal,fg_color='transparent');options.grid(row=3,column=0,columnspan=2,sticky='w',padx=20,pady=(0,15))
        self.label(options,'Đích:',12,MUTED).pack(side='left',padx=(0,7))
        self.goal_entry=ctk.CTkEntry(options,width=95,height=31,border_color=LINE,fg_color=BG,text_color=INK)
        self.goal_entry.insert(0,str(self.goal.read()['target']));self.goal_entry.pack(side='left',padx=(0,8))
        self.goal_save=self.button(options,'Lưu mục tiêu',self.save_goal,secondary=True,width=120,height=31)
        self.goal_save.pack(side='left',padx=(0,10))
        self.label(options,'0 = không giới hạn',11,MUTED).pack(side='left')
        calibration=ctk.CTkFrame(goal,fg_color='transparent')
        calibration.grid(row=4,column=0,columnspan=2,sticky='w',padx=20,pady=(0,9))
        self.label(calibration,'Hiện tại trong game:',12,MUTED).pack(side='left',padx=(0,7))
        self.current_entry=ctk.CTkEntry(calibration,width=95,height=31,border_color=LINE,fg_color=BG,text_color=INK)
        self.current_entry.insert(0,str(read_json(ROOT/'app'/'progress.json').get('runs',0)))
        self.current_entry.pack(side='left',padx=(0,8))
        self.current_save=self.button(calibration,'Đồng bộ lượt',self.calibrate_count,secondary=True,width=120,height=31)
        self.current_save.pack(side='left')
        self.label(goal,'Game reset tuần: nhập lại mốc hiện tại rồi Đồng bộ lượt. Lịch sử cũ vẫn được giữ.',11,MUTED,wraplength=610).grid(row=5,column=0,columnspan=2,sticky='w',padx=20,pady=(0,10))
        self.goal_eta=self.label(goal,'',12,TEAL,wraplength=610)
        self.goal_eta.grid(row=6,column=0,columnspan=2,sticky='w',padx=20,pady=(0,15))
        stats=ctk.CTkFrame(page,fg_color='transparent');stats.grid(row=2,column=0,sticky='ew',pady=(0,13));stats.grid_columnconfigure((0,1,2),weight=1)
        self.stat_values=[]
        for col,title in enumerate(('Lượt đã xong','Trung bình / lượt','Mua Sao Mai hôm nay')):
            item=self.card(stats);item.grid(row=0,column=col,sticky='nsew',padx=(0,8) if col<2 else (0,0))
            self.label(item,title,11,MUTED).pack(anchor='w',padx=16,pady=(13,3))
            value=self.label(item,'—',23,bold=True);value.pack(anchor='w',padx=16,pady=(0,13));self.stat_values.append(value)
        self.count,self.average,self.daily=self.stat_values
        policy=self.card(page);policy.grid(row=3,column=0,sticky='ew',pady=(0,13))
        daily=read_json(ROOT/'daily_rewards.json')
        self.fast_mode=tk.BooleanVar(value=self.reward_options.fast_enabled())
        self.fast_check=ctk.CTkCheckBox(policy,text='Chạy nhanh: bỏ Like, giảm chờ thao tác',variable=self.fast_mode,
              command=self.set_fast_mode,checkbox_width=18,checkbox_height=18,font=ctk.CTkFont('Segoe UI',12),text_color=INK,fg_color=TEAL)
        self.fast_check.pack(anchor='w',padx=18,pady=(15,8))
        self.skip_rewards=tk.BooleanVar(value=self.reward_options.skip_enabled())
        self.skip_check=ctk.CTkCheckBox(policy,text='Bỏ qua nhận thưởng, quay về chạy tiếp',variable=self.skip_rewards,
              command=self.set_skip_rewards,checkbox_width=18,checkbox_height=18,font=ctk.CTkFont('Segoe UI',12),text_color=INK,fg_color=TEAL)
        self.skip_check.pack(anchor='w',padx=18,pady=(3,8))
        self.auto_buy=tk.BooleanVar(value=bool(daily.get('auto_buy',False)))
        self.buy_check=ctk.CTkCheckBox(policy,text='Tự mua tối đa 2 lượt bằng Sao Mai mỗi ngày',variable=self.auto_buy,
              command=self.set_auto_buy,checkbox_width=18,checkbox_height=18,font=ctk.CTkFont('Segoe UI',12),text_color=INK,fg_color=TEAL)
        self.buy_check.pack(anchor='w',padx=18,pady=(3,5))
        self.policy_note=self.label(policy,'Mốc ngày mới 06:00 (UTC+7). Dừng công cụ để đổi tùy chọn.',11,MUTED)
        self.policy_note.pack(anchor='w',padx=18,pady=(0,14))
        history=self.card(page);history.grid(row=4,column=0,sticky='ew');history.grid_columnconfigure(0,weight=1)
        self.label(history,'Lượt gần đây',13,bold=True).grid(row=0,column=0,sticky='w',padx=18,pady=(13,8))
        self.button(history,'Log đầy đủ ↗',self.open_log,secondary=True,width=108,height=27).grid(row=0,column=1,padx=15,pady=(10,6))
        self.recent_labels=[]
        for i in range(4):
            row=self.label(history,'—',12,MUTED)
            row.grid(row=i+1,column=0,columnspan=2,sticky='ew',padx=18,pady=(0,6 if i<3 else 13));self.recent_labels.append(row)

    def build_setup(self):
        page=self.pages['setup']
        intro=self.card(page);intro.grid(row=0,column=0,sticky='ew',pady=(0,14));intro.grid_columnconfigure(0,weight=1)
        self.label(intro,'Kết nối với LDPlayer',19,bold=True).grid(row=0,column=0,sticky='w',padx=22,pady=(19,6))
        self.label(intro,'Mở giả lập và game trước. App sẽ kiểm tra thiết bị bằng ADB.',13,MUTED,wraplength=600).grid(row=1,column=0,sticky='w',padx=22,pady=(0,18))
        form=self.card(page);form.grid(row=1,column=0,sticky='ew',pady=(0,14));form.grid_columnconfigure(0,weight=1)
        config=self.connection.read()
        self.label(form,'Đường dẫn adb.exe',12,bold=True).grid(row=0,column=0,sticky='w',padx=20,pady=(18,7))
        self.adb_entry=ctk.CTkEntry(form,placeholder_text='Để trống để tự tìm trong thư mục LDPlayer',height=37,border_color=LINE,fg_color=BG,text_color=INK)
        self.adb_entry.grid(row=1,column=0,sticky='ew',padx=(20,9))
        if config.get('adb_path'):self.adb_entry.insert(0,config['adb_path'])
        self.button(form,'Chọn file',self.pick_adb,secondary=True,width=98,height=37).grid(row=1,column=1,padx=(0,20))
        self.label(form,'Máy ảo / thiết bị',12,bold=True).grid(row=2,column=0,sticky='w',padx=20,pady=(17,7))
        self.serial_var=tk.StringVar(value=config.get('serial') or 'Tự động')
        self.serial_menu=ctk.CTkComboBox(form,values=['Tự động'],variable=self.serial_var,height=37,border_color=LINE,fg_color=BG,button_color=SOFT,text_color=INK,dropdown_fg_color=PANEL,dropdown_text_color=INK)
        self.serial_menu.grid(row=3,column=0,sticky='ew',padx=20)
        row=ctk.CTkFrame(form,fg_color='transparent');row.grid(row=4,column=0,columnspan=2,sticky='w',padx=20,pady=19)
        self.check_button=self.button(row,'Kiểm tra kết nối',lambda:self.test_connection(),width=165)
        self.check_button.pack(side='left',padx=(0,9))
        self.button(row,'Lưu thiết lập',self.save_connection,secondary=True,width=140).pack(side='left')
        self.connection_note=self.label(page,'Chưa kiểm tra kết nối.',13,MUTED,wraplength=650)
        self.connection_note.grid(row=2,column=0,sticky='w',pady=(0,14))
        steps=self.card(page);steps.grid(row=3,column=0,sticky='ew')
        self.label(steps,'Chưa bật ADB?',15,bold=True).pack(anchor='w',padx=20,pady=(17,7))
        self.label(steps,'LDPlayer → Cài đặt → Mục khác → Debug ADB\nChọn Mở kết nối cục bộ, Lưu và khởi động lại khi được yêu cầu.',13,MUTED,wraplength=610).pack(anchor='w',padx=20,pady=(0,12))
        self.button(steps,'Xem hướng dẫn từng bước',lambda:self.show_page('guide'),secondary=True,width=205).pack(anchor='w',padx=20,pady=(0,18))

    def build_guide(self):
        page=self.pages['guide']
        top=ctk.CTkFrame(page,fg_color='transparent');top.grid(row=0,column=0,sticky='ew',pady=(0,14))
        self.button(top,'Mở bản hướng dẫn để chia sẻ ↗',self.open_guide,secondary=True,width=250).pack(side='left')
        self.button(top,'Tải Python',lambda:webbrowser.open('https://www.python.org/downloads/windows/'),secondary=True,width=105).pack(side='left',padx=(8,0))
        self.button(top,'Tải LDPlayer',lambda:webbrowser.open('https://www.ldplayer.net/'),secondary=True,width=115).pack(side='left',padx=(8,0))
        for index,section in enumerate(SECTIONS,1):
            item=self.card(page);item.grid(row=index,column=0,sticky='ew',pady=(0,12))
            self.label(item,section['title'],16,bold=True).pack(anchor='w',padx=20,pady=(17,8))
            self.label(item,section['body'],13,MUTED,wraplength=610).pack(anchor='w',padx=20,pady=(0,17))
            if section['image']:
                photo=self.image(section['image'],(600,311))
                ctk.CTkLabel(item,text='',image=photo).pack(anchor='w',padx=20,pady=(0,18))
        faq=self.card(page);faq.grid(row=len(SECTIONS)+1,column=0,sticky='ew')
        self.label(faq,'Câu hỏi thường gặp',17,bold=True).pack(anchor='w',padx=20,pady=(18,7))
        for question,answer in FAQ:
            self.label(faq,question,13,bold=True,wraplength=610).pack(anchor='w',padx=20,pady=(9,4))
            self.label(faq,answer,12,MUTED,wraplength=610).pack(anchor='w',padx=20,pady=(0,10))

    def show_page(self,key):
        self.page=key
        for frame in self.pages.values():frame.grid_remove()
        self.pages[key].grid(row=0,column=0,sticky='nsew')
        titles={'home':('Trang chủ','Các công cụ của guild, trong một app.'),'dungeon':('Phụ bản hằng ngày','Tự chạy ải, Like đồng đội và nhận thưởng.'),'setup':('Kết nối & thiết lập','Chuẩn bị LDPlayer một lần trước khi dùng.'),'guide':('Hướng dẫn cho member','Thiết lập từng bước, không cần thao tác dòng lệnh khi chạy.')}
        titles['updates']=('Phiên bản & cập nhật','Nhận bản mới và giữ nguyên dữ liệu của m.')
        self.page_title.configure(text=titles[key][0]);self.page_subtitle.configure(text=titles[key][1])
        for name,button in self.nav.items():button.configure(fg_color='#2A3547' if name==key else 'transparent',text_color=TEAL if name==key else '#B7C4D6')

    def notify(self,title,detail='',page=None):
        self.notice_until=time.time()+6
        self.status.configure(text=title,text_color=AMBER);self.detail.configure(text=detail)
        self.connection_note.configure(text=detail or title,text_color=AMBER)
        if page:self.show_page(page)

    def run_tool(self):
        if self.manager and self.manager.is_running():self.command(False)
        else:self.test_connection(action='start')

    def stop_tool(self):
        if self.manager:self.manager.request_stop()

    def set_after_round(self):
        path=ROOT/'pause-after-round.flag'
        path.touch() if self.after_round.get() else path.unlink(missing_ok=True)

    def change_mode(self,label):
        if self.manager and self.manager.is_running():
            self.mode_choice.set(selected_mode(ROOT)['label'])
            self.notify('Dừng bot trước khi đổi ải','Dừng công cụ, chọn phụ bản rồi bấm Bắt đầu.')
            return
        for mode in MODES.values():
            if mode['label']==label:
                try:
                    save_mode(ROOT,mode['id'])
                except (OSError, RuntimeError) as error:
                    self.mode_choice.set(selected_mode(ROOT)['label'])
                    self.notify('Chưa đổi được phụ bản',str(error))
                break

    def set_auto_buy(self):
        if self.manager and self.manager.is_running():return
        rewards=DailyRewards(ROOT);rewards.data['auto_buy']=self.auto_buy.get()
        if self.auto_buy.get():rewards.data.update(currency='Sao Mai',max_extra_per_day=2,max_daily_cost=None)
        rewards.save()

    def set_skip_rewards(self):
        if self.manager and self.manager.is_running():
            self.skip_rewards.set(self.reward_options.skip_enabled())
            return
        self.reward_options.save(self.skip_rewards.get())
        self.refresh(schedule=False)

    def set_fast_mode(self):
        if self.manager and self.manager.is_running():
            self.fast_mode.set(self.reward_options.fast_enabled())
            return
        self.reward_options.save(fast_mode=self.fast_mode.get())
        self.refresh(schedule=False)

    def save_goal(self):
        if self.manager and self.manager.is_running():
            self.notify('Dừng công cụ trước khi đổi mục tiêu.');return
        try:
            self.goal.set_target(int(self.goal_entry.get().strip()))
            self.refresh(schedule=False)
        except (ValueError,OSError):
            self.notify('Mục tiêu phải là số nguyên từ 0 trở lên.')

    def calibrate_count(self):
        if self.manager and self.manager.is_running():
            self.notify('Dừng công cụ trước khi đồng bộ lượt.');return
        try:
            current=int(self.current_entry.get().strip())
            target=int(self.goal_entry.get().strip())
            self.goal.calibrate(current,target,'dashboard_manual_count')
            self.history_signature=None
            self.refresh(schedule=False)
        except (ValueError,OSError,RuntimeError) as error:
            self.notify('Chưa đồng bộ được lượt.',str(error))

    def pick_adb(self):
        path=filedialog.askopenfilename(parent=self.root,title='Chọn adb.exe trong thư mục LDPlayer',filetypes=[('Android Debug Bridge','adb.exe')])
        if path:self.adb_entry.delete(0,'end');self.adb_entry.insert(0,path)

    def save_connection(self,silent=False):
        path=self.adb_entry.get().strip();serial=self.serial_var.get().strip()
        serial='' if serial=='Tự động' else serial
        before=self.connection.read()
        if self.manager and self.manager.is_running() and (path!=before.get('adb_path','') or serial!=before.get('serial','')):
            self.notify('Dừng công cụ trước khi đổi thiết bị.','Bấm Dừng ở Phụ bản hằng ngày, rồi lưu kết nối mới.',page='setup');return False
        self.connection.save(path,serial)
        if not silent:self.connection_note.configure(text='Đã lưu. Bấm Kiểm tra kết nối để xác nhận.',text_color=TEAL)
        return True

    def test_connection(self,action=None):
        if self.closing or self.checking:return
        if not self.save_connection(silent=True):return
        self.checking=True;self.check_button.configure(state='disabled',text='Đang kiểm tra…')
        self.connection_note.configure(text='Đang tìm LDPlayer và đọc màn hình thiết bị…',text_color=MUTED)
        def work():
            try:self.events.put(('connection',self.connection.probe(),action))
            except Exception as error:self.events.put(('connection',dict(ok=False,error=str(error)),action))
        threading.Thread(target=work,daemon=True).start()

    def request_scan(self):
        if not self.closing:self.test_connection(action='scan')

    def open_guide(self):
        os.startfile(ROOT/'HUONG_DAN.html')

    def drain_events(self):
        while True:
            try:kind,data,action=self.events.get_nowait()
            except queue.Empty:break
            if kind=='update':
                self.update_event(data,action);continue
            if kind=='connection':
                self.checking=False;self.check_button.configure(state='normal',text='Kiểm tra kết nối')
                if not data.get('ok'):
                    self.connection_note.configure(text=data.get('error','Không kết nối được LDPlayer.'),text_color=AMBER)
                    if action:self.show_page('setup')
                    continue
                self.serial_menu.configure(values=['Tự động']+data.get('devices',[]))
                message=f"Đã kết nối {data['serial']} · {data['width']} × {data['height']}"
                if not data['resolution_ok']:message+='\nĐặt 1600 × 900, DPI 240 theo hướng dẫn rồi kiểm tra lại.'
                self.connection_note.configure(text=message,text_color=TEAL if data['resolution_ok'] else AMBER)
                if action=='start':
                    if data['resolution_ok']:self.command(False)
                    else:self.show_page('setup')
                elif action=='scan' and self.manager:
                    self.manager.request_profile_scan()

    def update_profile(self):
        profile=read_json(ROOT/'character.json');pending=(ROOT/'scan-character.flag').exists()
        signature=(profile.get('scanned_at'),profile.get('name'),profile.get('avatar'),pending)
        if signature==self.profile_signature:return
        self.profile_signature=signature
        self.character_name.configure(text=profile.get('name') or 'Member')
        self.character_detail.configure(text='Chờ màn Nhà / kết quả' if pending else ('Đã nhận diện' if profile.get('name') else 'Chưa quét nhân vật'))
        avatar=ROOT/profile.get('avatar','character-avatar-ui.png')
        if profile.get('avatar') and avatar.exists():
            self.avatar_image=ctk.CTkImage(Image.open(avatar),size=(40,40));self.avatar.configure(image=self.avatar_image)
        else:self.avatar.configure(image=self.logo_small)

    def refresh(self,schedule=True):
        if self.closing:return
        self.drain_events()
        request=ROOT/'show-window.flag'
        if request.exists():request.unlink(missing_ok=True);self.root.deiconify();self.root.lift()
        data=read_json(ROOT/'status.json');progress=read_json(ROOT/'app'/'progress.json');daily=read_json(ROOT/'daily_rewards.json')
        self.history.refresh();self.update_profile()
        runs=max(data.get('runs',0),progress.get('runs',0),max(self.history.entries,default=0))
        stats=self.history.summary(selected_mode(ROOT)['id'])
        self.count.configure(text=str(runs));self.average.configure(text=format_duration(stats['average_seconds']))
        bought=daily.get('days',{}).get(game_day(),{}).get('bought',0);self.daily.configure(text=f'{bought} / 2')
        goal=self.goal.progress(runs)
        cycle=stats['average_cycle_seconds']
        if goal['remaining'] and cycle and stats['cycle_samples']>=3:
            minutes=round(goal['remaining']*cycle/60)
            self.goal_eta.configure(text=f'Ước tính còn ~{minutes//60} giờ {minutes%60:02d} phút · trung bình {format_duration(cycle)}/vòng, gồm chờ giữa lượt.')
        else:
            self.goal_eta.configure(text='Đã đạt mục tiêu.' if goal['reached'] else 'Ước tính thời gian sẽ hiện khi có đủ lịch sử các vòng chạy.')
        if goal['target']:
            self.goal_value.configure(text=f"{runs} / {goal['target']} lượt")
            self.goal_remaining.configure(text=f"Còn {goal['remaining']} lượt" if not goal['reached'] else 'Đã đạt mục tiêu')
            self.goal_bar.set(goal['fraction'])
            self.home_summary.configure(text=f"Tiến độ mục tiêu: {runs}/{goal['target']}  ·  Còn {goal['remaining']} lượt")
        else:
            self.goal_value.configure(text=f'{runs} lượt · Không giới hạn')
            self.goal_remaining.configure(text='Dừng thủ công khi cần');self.goal_bar.set(0)
            self.home_summary.configure(text=f"Đã hoàn thành {runs} lượt  ·  Trung bình {format_duration(stats['average_seconds'])}/lượt")
        milestone=goal['next_milestone']
        self.goal_milestone.configure(text=f'Mốc tiếp: {milestone[0]} — {milestone[1]} · còn {max(0,milestone[0]-runs)} lượt' if milestone else 'Đã đủ mốc 500 — Người Tiên Phong')
        self.after_round.set((ROOT/'pause-after-round.flag').exists())
        signature=(self.history.signature, selected_mode(ROOT)['id'])
        if signature!=self.history_signature:
            self.history_signature=signature
            rows=stats['recent'][:4]
            for index,label in enumerate(self.recent_labels):
                row=rows[index] if index<len(rows) else None
                label.configure(text=f"#{row['round']}       {row['completed_at'][11:]}       {format_duration(row['duration_seconds'])}" if row else '—')
        running=self.manager.is_running() if self.manager else False
        self.mode_combo.configure(state='disabled' if running else 'normal')
        self.update_controls(running)
        live=running and time.time()-data.get('heartbeat',0)<30
        paused=data.get('mode')=='paused';requested=(ROOT/'pause.flag').exists()
        cleanup=bool(data.get('result_cleanup_pending'))
        can_start=(not running or requested) and (not goal['reached'] or cleanup)
        self.resume.configure(state='normal' if can_start else 'disabled',text='Tiếp tục' if running else 'Bắt đầu')
        self.pause.configure(state='normal' if live and not requested else 'disabled')
        self.stop_button.configure(state='normal' if running else 'disabled')
        skip=self.reward_options.skip_enabled()
        fast=self.reward_options.fast_enabled()
        self.fast_check.configure(state='disabled' if running else 'normal')
        self.skip_check.configure(state='disabled' if running else 'normal')
        self.buy_check.configure(state='disabled' if running or skip else 'normal')
        likes='Bỏ Like' if fast else '4 vị trí Like'
        reward='Bỏ qua nhận thưởng' if skip else 'Tự nhận thưởng'
        self.policy_note.configure(text=('Bỏ nhận thưởng: không nhận quà, không mua lượt Sao Mai.' if skip else 'Mốc ngày mới 06:00 (UTC+7). Dừng công cụ để đổi tùy chọn.')+(' Chạy nhanh đang bỏ Like.' if fast else ''))
        self.run_features.configure(text=f'{likes}   ·   {reward}   ·   Tự phục hồi màn kẹt')
        self.goal_entry.configure(state='disabled' if running else 'normal')
        self.goal_save.configure(state='disabled' if running else 'normal')
        self.current_entry.configure(state='disabled' if running else 'normal')
        self.current_save.configure(state='disabled' if running else 'normal')
        if time.time()>=self.notice_until:
            if goal['reached'] and not cleanup:message,color,detail='Đã đạt mục tiêu',TEAL,'Đã đủ lượt; tool không ghép thêm ải mới.'
            elif goal['reached'] and cleanup:message,color,detail='Hoàn tất lượt cuối',TEAL,('Bỏ nhận thưởng rồi về sảnh và dừng.' if skip else 'Nhận thưởng rồi về sảnh và dừng.')
            elif not running and data.get('mode') in ('crashed','running','recovering','error'):
                message,color,detail='Bot đã dừng do lỗi',AMBER,data.get('runtime_error') or data.get('error') or 'Bot thoát bất thường. Xem error.log; tiến độ vẫn được giữ để chạy tiếp.'
            elif not running:message,color,detail='Sẵn sàng',TEAL,'Để game ở màn Nhà hoặc Phụ bản, rồi bấm Bắt đầu.'
            elif not live:message,color,detail='Đang khởi động',TEAL,'Đang kết nối công cụ…'
            elif requested:message,color,detail='Đã tạm dừng',AMBER,'Bấm Tiếp tục khi muốn chạy lại.'
            elif data.get('mode')=='recovering':message,color,detail='Đang phục hồi',AMBER,data.get('recovery_message') or data.get('runtime_error') or data.get('error') or ''
            elif data.get('mode')=='error':message,color,detail='Đang kết nối lại',AMBER,data.get('error') or ''
            else:
                message,color,detail='Đang chạy',TEAL,STATES.get(data.get('state'),'Đang nhận diện màn hình')
                if data.get('state') in ('menu','menu_other','lobby'):
                    detail += ' · ' + selected_mode(ROOT)['label']
            if requested and data.get('runtime_error'):detail=data['runtime_error']
            elif requested and daily.get('last_message'):detail=daily['last_message']
            self.status.configure(text=message,text_color=color);self.detail.configure(text=detail)
        if schedule:self.root.after(500,self.refresh)
