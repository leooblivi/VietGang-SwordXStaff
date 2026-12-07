"""Game-themed desktop views; automation and saved data use the existing actions."""
import tkinter as tk
from pathlib import Path
import customtkinter as ctk
from PIL import Image, ImageDraw, ImageOps, ImageTk

from dashboard_v3 import Dashboard as DashboardBase, read_json
from dashboard_v3 import ROOT, BG, INK, MUTED, LINE, TEAL, SOFT, NAV, PANEL, AMBER
from automation_modes import MODES, selected_mode


def scene_for(mode):
    return 'guide-dungeon-mountain.png' if mode['id'].startswith('nui_') else 'guide-dungeon-palace.png'


class GameBanner(ctk.CTkFrame):
    """Responsive scenery with a dark scrim and readable text drawn above it."""
    def __init__(self, parent, scene, height=144, eyebrow='', title='', subtitle=''):
        super().__init__(parent, height=height, fg_color=NAV, corner_radius=14)
        self.pack_propagate(False)
        self.scene, self.eyebrow, self.title, self.subtitle = scene, eyebrow, title, subtitle
        self.canvas = tk.Canvas(self, bg=NAV, bd=0, highlightthickness=0, height=height)
        self.canvas.pack(fill='both', expand=True)
        self.pending = None
        self.source = None
        self.loaded_scene = None
        self.last_size = None
        self.canvas.bind('<Configure>', self.schedule)
        self.bind('<Destroy>', self.cancel_render, add='+')

    def cancel_render(self, event=None):
        if self.pending:
            self.after_cancel(self.pending)
            self.pending = None

    def schedule(self, event=None):
        self.cancel_render()
        self.pending = self.after(60, self.render)

    def set_content(self, scene, eyebrow='', title='', subtitle=''):
        values = (scene, eyebrow, title, subtitle)
        if values == (self.scene, self.eyebrow, self.title, self.subtitle):
            return
        self.scene, self.eyebrow, self.title, self.subtitle = values
        self.last_size = None
        self.schedule()

    def render(self):
        self.pending = None
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        if width < 10 or height < 10 or self.last_size == (width, height):
            return
        self.last_size = (width, height)
        if self.loaded_scene != self.scene:
            with Image.open(ROOT/'assets'/self.scene) as source:
                self.source = source.convert('RGB')
            self.loaded_scene = self.scene
        picture = ImageOps.fit(self.source, (width, height), Image.Resampling.LANCZOS,
                               centering=(0.5, 0.46)).convert('RGBA')
        shade = Image.new('RGBA', (width, height))
        draw = ImageDraw.Draw(shade)
        for x in range(width):
            alpha = int(242 - 166 * min(1, x / max(1, width * 0.85))) if self.title else 28
            draw.line((x, 0, x, height), fill=(10, 19, 32, alpha))
        picture = Image.alpha_composite(picture, shade)
        mask = Image.new('L', (width, height))
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, width-1, height-1), radius=14, fill=255)
        picture.putalpha(mask)
        self.photo = ImageTk.PhotoImage(picture)
        self.canvas.delete('all')
        self.canvas.create_image(0, 0, anchor='nw', image=self.photo)
        if self.title:
            self.canvas.create_text(24, 19, anchor='nw', text=self.eyebrow,
                                    fill=TEAL, font=('Segoe UI', 9, 'bold'))
            self.canvas.create_text(23, 42, anchor='nw', text=self.title,
                                    fill=INK, font=('Segoe UI', 20, 'bold'), width=width-70)
            self.canvas.create_text(24, 91, anchor='nw', text=self.subtitle,
                                    fill='#CCD3DE', font=('Segoe UI', 10), width=width-70)
        self.canvas.create_line(width-50, 18, width-20, 18, fill=TEAL, width=2)


class Dashboard(DashboardBase):
    def build_home(self):
        page = self.pages['home']
        hero = GameBanner(page, 'guide-dungeon-palace.png', height=184,
                          eyebrow='HỘI QUÁN VIETGANG', title='Lượt tiếp theo, cùng đồng đội.',
                          subtitle='Chọn phụ bản, đặt mục tiêu và sẵn sàng xuất phát.')
        hero.grid(row=0, column=0, sticky='ew', pady=(0,18))
        self.button(hero, 'Vào phụ bản  →', lambda:self.show_page('dungeon'),
                    width=172, height=38).place(x=24, y=129)
        heading = ctk.CTkFrame(page, fg_color='transparent')
        heading.grid(row=1,column=0,sticky='ew',pady=(0,11))
        self.label(heading,'Chọn điểm đến',18,bold=True).pack(side='left')
        self.label(heading,'Chọn độ khó để mở công cụ',12,MUTED).pack(side='right')
        grid = ctk.CTkFrame(page,fg_color='transparent')
        grid.grid(row=2,column=0,sticky='ew');grid.grid_columnconfigure((0,1),weight=1,uniform='destinations')
        self.quick_buttons = []
        entries = [('Núi Cơ Thần','guide-dungeon-mountain.png',['nui_co_than_hard']),
                   ('Di Tích Cung Điện Biển','guide-dungeon-palace.png',['sea_palace_normal','sea_palace_hard'])]
        for col,(name,scene,modes) in enumerate(entries):
            card=self.card(grid)
            card.grid(row=0,column=col,sticky='nsew',padx=(0,7) if col==0 else (7,0))
            art=GameBanner(card,scene,height=140)
            art.pack(fill='x',padx=8,pady=(8,0))
            self.label(card,name,17,bold=True,wraplength=350).pack(anchor='w',padx=17,pady=(12,4))
            self.label(card,'PHỤ BẢN HẰNG NGÀY',10,TEAL,True).pack(anchor='w',padx=17)
            row=ctk.CTkFrame(card,fg_color='transparent');row.pack(fill='x',padx=17,pady=(13,17))
            for mode_id in modes:
                button=self.button(row,MODES[mode_id]['difficulty']+'  →',
                                   lambda key=mode_id:self.open_dungeon(key),secondary=True,width=105,height=34)
                button.pack(side='left',padx=(0,8));self.quick_buttons.append((mode_id,button))
        self.home_summary=self.label(page,'',12,MUTED)
        self.home_summary.grid(row=3,column=0,sticky='w',pady=(15,14))
        shortcuts=self.card(page);shortcuts.grid(row=4,column=0,sticky='ew')
        shortcuts.grid_columnconfigure(0,weight=1)
        self.label(shortcuts,'Chuẩn bị trước khi vào ải',14,bold=True).grid(row=0,column=0,sticky='w',padx=18,pady=(15,11))
        row=ctk.CTkFrame(shortcuts,fg_color='transparent');row.grid(row=1,column=0,sticky='w',padx=18,pady=(0,16))
        for title,action in [('Kết nối LDPlayer',lambda:self.show_page('setup')),
                             ('Quét nhân vật',self.request_scan),('Hướng dẫn',lambda:self.show_page('guide'))]:
            self.button(row,title,action,secondary=True,width=150,height=34).pack(side='left',padx=(0,9))

    def build_dungeon(self):
        page=self.pages['dungeon'];mode=selected_mode(ROOT)
        self.dungeon_banner=GameBanner(page,scene_for(mode),height=133,
                                      eyebrow='PHỤ BẢN HẰNG NGÀY  /  '+mode['difficulty'].upper(),
                                      title=mode['name'],subtitle='Tự vào đúng ải và tiếp tục những lượt kế tiếp.')
        self.dungeon_banner.grid(row=0,column=0,sticky='ew',pady=(0,11))
        selector=ctk.CTkFrame(page,fg_color='transparent')
        selector.grid(row=1,column=0,sticky='ew',pady=(0,14));selector.grid_columnconfigure(1,weight=1)
        self.label(selector,'Ải & độ khó',12,MUTED).grid(row=0,column=0,padx=(0,12))
        self.mode_choice=tk.StringVar(value=mode['label'])
        self.mode_combo=ctk.CTkOptionMenu(selector,values=[m['label'] for m in MODES.values() if m['enabled']],
                variable=self.mode_choice,command=self.change_mode,width=365,height=37,
                fg_color=PANEL,button_color=SOFT,button_hover_color='#3B4E69',text_color=INK,
                text_color_disabled='#76859C',dropdown_fg_color=PANEL,dropdown_hover_color=SOFT,dropdown_text_color=INK)
        self.mode_combo.grid(row=0,column=1,sticky='w')
        self.label(selector,'Đổi khi bot đã dừng',11,MUTED).grid(row=0,column=2,padx=(12,0))

        stats=ctk.CTkFrame(page,fg_color='transparent');stats.grid(row=2,column=0,sticky='ew',pady=(0,12))
        stats.grid_columnconfigure((0,1,2),weight=1,uniform='stats')
        self.stat_values=[]
        for col,title in enumerate(('LƯỢT ĐÃ XONG','TRUNG BÌNH / LƯỢT','LƯỢT MUA HÔM NAY')):
            item=self.card(stats);item.grid(row=0,column=col,sticky='nsew',padx=(0,8) if col<2 else 0)
            self.label(item,title,10,MUTED,True).pack(anchor='w',padx=16,pady=(13,2))
            value=self.label(item,'—',23,bold=True);value.pack(anchor='w',padx=16,pady=(0,10));self.stat_values.append(value)
        self.count,self.average,self.daily=self.stat_values

        settings_row=ctk.CTkFrame(page,fg_color='transparent')
        settings_row.grid(row=3,column=0,sticky='ew',pady=(0,12))
        settings_row.grid_columnconfigure(0,weight=3,uniform='run-settings')
        settings_row.grid_columnconfigure(1,weight=2,uniform='run-settings')
        goal=self.card(settings_row);goal.grid(row=0,column=0,sticky='nsew',padx=(0,8));goal.grid_columnconfigure(0,weight=1)
        self.goal_value=self.label(goal,'',20,bold=True);self.goal_value.grid(row=0,column=0,sticky='w',padx=18,pady=(14,4))
        self.goal_remaining=self.label(goal,'',12,TEAL,True);self.goal_remaining.grid(row=0,column=1,sticky='e',padx=18,pady=(14,4))
        self.goal_bar=ctk.CTkProgressBar(goal,height=9,progress_color=TEAL,fg_color=SOFT)
        self.goal_bar.grid(row=1,column=0,columnspan=2,sticky='ew',padx=18,pady=(6,9));self.goal_bar.set(0)
        self.goal_milestone=self.label(goal,'',11,MUTED,wraplength=410);self.goal_milestone.grid(row=2,column=0,columnspan=2,sticky='w',padx=18,pady=(0,4))
        self.goal_eta=self.label(goal,'',11,MUTED,wraplength=410)
        self.goal_eta.grid(row=3,column=0,columnspan=2,sticky='w',padx=18,pady=(0,7))
        self.goal_toggle=self.button(goal,'Chỉnh mục tiêu / Đồng bộ lượt  ▾',self.toggle_goal,secondary=True,width=263,height=30)
        self.goal_toggle.grid(row=4,column=0,columnspan=2,sticky='w',padx=18,pady=(0,14))
        self.goal_editor=ctk.CTkFrame(goal,fg_color='transparent')
        self.goal_editor.grid(row=5,column=0,columnspan=2,sticky='ew',padx=18,pady=(0,15))
        self.goal_editor.grid_columnconfigure((0,1),weight=1)
        for col,title,kind in [(0,'Đích muốn đạt · 0 = không giới hạn','goal'),(1,'Hiện tại trong game · sau reset tuần','current')]:
            frame=ctk.CTkFrame(self.goal_editor,fg_color='transparent')
            frame.grid(row=col,column=0,columnspan=2,sticky='ew',pady=(0,10) if col==0 else 0)
            self.label(frame,title,11,MUTED).pack(anchor='w',pady=(0,7))
            row=ctk.CTkFrame(frame,fg_color='transparent');row.pack(anchor='w')
            entry=ctk.CTkEntry(row,width=94,height=34,border_color=LINE,fg_color=BG,text_color=INK)
            entry.insert(0,str(self.goal.read()['target']) if kind=='goal' else str(read_json(ROOT/'app/progress.json').get('runs',0)))
            entry.pack(side='left',padx=(0,8))
            save=self.button(row,'Lưu mục tiêu' if kind=='goal' else 'Đồng bộ lượt',
                             self.save_goal if kind=='goal' else self.calibrate_count,secondary=True,width=122,height=34)
            save.pack(side='left')
            if kind=='goal':self.goal_entry,self.goal_save=entry,save
            else:self.current_entry,self.current_save=entry,save
        self.goal_editor.grid_remove();self.goal_expanded=False

        policy=self.card(settings_row);policy.grid(row=0,column=1,sticky='nsew')
        self.label(policy,'Cách chạy',14,bold=True).pack(anchor='w',padx=18,pady=(14,10))
        daily=read_json(ROOT/'daily_rewards.json')
        self.fast_mode=tk.BooleanVar(value=self.reward_options.fast_enabled())
        self.skip_rewards=tk.BooleanVar(value=self.reward_options.skip_enabled())
        self.auto_buy=tk.BooleanVar(value=bool(daily.get('auto_buy',False)))
        self.fast_check=self.switch(policy,'Chạy nhanh (bỏ Like)',self.fast_mode,self.set_fast_mode)
        self.skip_check=self.switch(policy,'Bỏ nhận thưởng',self.skip_rewards,self.set_skip_rewards)
        self.buy_check=self.switch(policy,'Mua 2 lượt bằng Sao Mai',self.auto_buy,self.set_auto_buy)
        self.policy_note=self.label(policy,'',11,MUTED,wraplength=260);self.policy_note.pack(anchor='w',padx=18,pady=(3,12))
        history=self.card(page);history.grid(row=4,column=0,sticky='ew');history.grid_columnconfigure(0,weight=1)
        self.label(history,'Lượt gần đây',12,bold=True).grid(row=0,column=0,sticky='w',padx=17,pady=(10,5))
        self.button(history,'Mở log ↗',self.open_log,secondary=True,width=96,height=27).grid(row=0,column=1,padx=15,pady=(8,5))
        self.recent_labels=[]
        for i in range(3):
            label=self.label(history,'—',11,MUTED)
            label.grid(row=i+1,column=0,columnspan=2,sticky='w',padx=17,pady=(0,5 if i<2 else 10));self.recent_labels.append(label)

        self.control_bar=self.card(self.main);self.control_bar.grid_columnconfigure(0,weight=1)
        self.status=self.label(self.control_bar,'Sẵn sàng',14,TEAL,True)
        self.status.grid(row=0,column=0,sticky='w',padx=18,pady=(12,0))
        self.detail=self.label(self.control_bar,'',11,MUTED,wraplength=350)
        self.detail.grid(row=1,column=0,sticky='w',padx=18,pady=(0,6))
        self.after_round=tk.BooleanVar(value=(ROOT/'pause-after-round.flag').exists())
        self.after_check=ctk.CTkCheckBox(self.control_bar,text='Nghỉ sau lượt này',variable=self.after_round,
                command=self.set_after_round,checkbox_width=16,checkbox_height=16,font=ctk.CTkFont('Segoe UI',11),
                text_color=MUTED,fg_color=TEAL,checkmark_color=BG,border_color='#718099',hover_color=SOFT)
        self.after_check.grid(row=2,column=0,sticky='w',padx=18,pady=(0,12))
        controls=ctk.CTkFrame(self.control_bar,fg_color='transparent')
        controls.grid(row=0,column=1,rowspan=3,padx=18,pady=17)
        self.resume=self.button(controls,'Bắt đầu',self.run_tool,width=150,height=46);self.resume.pack(side='left',padx=(0,8))
        self.pause=self.button(controls,'Tạm dừng',lambda:self.command(True),secondary=True,width=112,height=46)
        self.pause.pack(side='left',padx=(0,8))
        self.stop_button=ctk.CTkButton(controls,text='Dừng',command=self.stop_tool,width=74,height=46,
                fg_color='#3E2831',hover_color='#61323E',text_color='#FFB3B7',text_color_disabled='#76606A',corner_radius=9)
        self.stop_button.pack(side='left')
        self.run_features=self.label(page,'',11,MUTED)
        self.mode_art_signature=None

    def switch(self,parent,text,variable,command):
        widget=ctk.CTkSwitch(parent,text=text,variable=variable,command=command,
                font=ctk.CTkFont('Segoe UI',12),text_color=INK,text_color_disabled='#718099',
                progress_color=TEAL,fg_color='#334158',button_color=INK,button_hover_color='#FFFFFF',
                switch_width=38,switch_height=20)
        widget.pack(anchor='w',padx=18,pady=(0,10))
        return widget

    def toggle_goal(self):
        self.goal_expanded=not self.goal_expanded
        if self.goal_expanded:self.goal_editor.grid()
        else:self.goal_editor.grid_remove()
        self.goal_toggle.configure(text='Chỉnh mục tiêu / Đồng bộ lượt  '+('▴' if self.goal_expanded else '▾'))

    def open_dungeon(self,mode_id):
        self.change_mode(MODES[mode_id]['label'])
        self.show_page('dungeon')

    def show_page(self,key):
        super().show_page(key)
        if key=='dungeon':self.control_bar.grid(row=2,column=0,sticky='ew',padx=28,pady=(0,12))
        else:self.control_bar.grid_remove()
        subtitles={'home':'Điểm hẹn của guild. Chọn hành trình của m.',
                   'dungeon':'Chọn ải → chỉnh cách chạy → Bắt đầu.'}
        if key in subtitles:self.page_subtitle.configure(text=subtitles[key])

    def change_mode(self,label):
        super().change_mode(label)
        self.refresh(schedule=False)

    def refresh(self,schedule=True):
        super().refresh(schedule=schedule)
        if self.closing:return
        mode=selected_mode(ROOT)
        if self.mode_art_signature!=mode['id']:
            self.mode_art_signature=mode['id'];self.mode_choice.set(mode['label'])
            self.dungeon_banner.set_content(scene_for(mode),
                'PHỤ BẢN HẰNG NGÀY  /  '+mode['difficulty'].upper(),mode['name'],
                'Tự vào đúng ải và tiếp tục những lượt kế tiếp.')
            for mode_id,button in self.quick_buttons:
                selected=mode_id==mode['id']
                button.configure(fg_color=TEAL if selected else SOFT,text_color=BG if selected else INK)
