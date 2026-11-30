from pathlib import Path
from html import escape
from PIL import Image,ImageDraw,ImageFont
from user_guide import SECTIONS,FAQ,SOURCE
ROOT=Path(__file__).resolve().parent
assets=ROOT/'assets'
font_path=Path(r'C:\Windows\Fonts\segoeui.ttf')
bold_path=Path(r'C:\Windows\Fonts\segoeuib.ttf')
def font(size,bold=False):
    return ImageFont.truetype(str(bold_path if bold else font_path),size)
def panel(kind):
    im=Image.new('RGB',(1100,570),'#eef3f8')
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((25,25,1075,545),radius=22,fill='#20232b')
    d.rounded_rectangle((25,25,280,545),radius=22,fill='#2c303a')
    d.text((55,52),'Cài đặt LDPlayer 9',font=font(23,True),fill='white')
    labels=['Hiển thị','Hiệu năng','Mẫu điện thoại','Âm thanh','Mạng','Mục khác']
    selected=0 if kind=='display' else 5
    for i,label in enumerate(labels):
        y=122+i*55
        if i==selected:d.rounded_rectangle((44,y-7,258,y+36),radius=10,fill='#47546a')
        d.text((60,y),label,font=font(21),fill='#f2f5fa' if i==selected else '#b7c0ce')
    d.text((320,58),'Hiển thị' if kind=='display' else 'Mục khác',font=font(30,True),fill='white')
    if kind=='display':
        d.text((320,145),'Độ phân giải',font=font(22),fill='#d9dfeb')
        d.rounded_rectangle((535,130,730,180),radius=9,fill='#5b65dc')
        d.text((588,138),'Ngang',font=font(24,True),fill='white')
        d.rounded_rectangle((335,240,1020,320),radius=13,fill='#253d3d',outline='#64d3b6',width=3)
        d.ellipse((360,263,391,294),outline='#64d3b6',width=3)
        d.ellipse((369,272,382,285),fill='#64d3b6')
        d.text((415,255),'1600 × 900 (DPI 240)',font=font(28,True),fill='white')
    else:
        d.text((320,158),'Debug ADB / ADB debugging',font=font(24),fill='#d9dfeb')
        d.rounded_rectangle((320,225,1020,320),radius=13,fill='#253d3d',outline='#64d3b6',width=3)
        d.text((345,245),'Mở kết nối cục bộ',font=font(29,True),fill='white')
        d.text((345,285),'Open local connection',font=font(17),fill='#9ed8ca')
        d.polygon([(975,265),(987,278),(999,265)],fill='#9ed8ca')
    d.rounded_rectangle((700,421,1015,489),radius=12,fill='#6258df')
    d.text((829,433),'Lưu',font=font(27,True),fill='white')
    d.text((321,506),'Minh họa vị trí; giao diện thực tế có thể khác theo phiên bản.',font=font(16),fill='#9aa7bb')
    im.save(assets/f'guide-{kind}.png')
panel('adb');panel('display')
cards=[]
for section in SECTIONS:
    picture=f'<img src="assets/{section["image"]}" alt="{escape(section["title"])}">' if section['image'] else ''
    cards.append(f'<section><h2>{escape(section["title"])}</h2><p>{escape(section["body"])}</p>{picture}</section>')
questions=''.join(f'<h3>{escape(q)}</h3><p>{escape(a)}</p>' for q,a in FAQ)
html='''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>VietGang SwordXStaff · Hướng dẫn guild</title><style>body{margin:0;background:#f1f5fa;color:#18283e;font:16px/1.7 system-ui,Segoe UI,sans-serif}main{max-width:880px;margin:40px auto;padding:0 22px}header{display:flex;gap:20px;align-items:center;margin-bottom:26px}header img{width:90px;height:90px}h1{font-size:30px;line-height:1.2;margin:0 0 8px}header p{margin:0;color:#64748b}section{background:white;border:1px solid #e1e8f0;border-radius:18px;padding:25px;margin:18px 0}h2{font-size:21px;margin:0 0 12px}h3{font-size:17px;margin-bottom:5px}p{margin:8px 0}section img{width:100%;border-radius:13px;margin-top:15px}footer{color:#697a90;font-size:13px;margin:28px 0}a{color:#087f78}.tag{background:#dcf5ed;color:#087f78;padding:4px 10px;border-radius:20px;font-size:12px;font-weight:700}</style><main><header><img src="assets/logo-128.png"><div><span class="tag">GUILD TOOLKIT</span><h1>VietGang SwordXStaff</h1><p>Thiết lập một lần · Mở công cụ khi cần</p></div></header>'''+''.join(cards)+'<section><h2>Câu hỏi thường gặp</h2>'+questions+f'</section><footer>Hướng dẫn này dùng cho bộ tool VietGang SwordXStaff trên Windows. Phần ADB tham khảo <a href="{SOURCE}">tài liệu LDPlayer</a>; tool chỉ cần bước kết nối cục bộ được mô tả ở trên.</footer></main></html>'
(ROOT/'HUONG_DAN.html').write_text(html,encoding='utf-8')
html=html.replace('</header>','</header><p><a href="https://www.python.org/downloads/windows/">Tải Python cho Windows</a> · <a href="https://www.ldplayer.net/">Tải LDPlayer chính thức</a></p>',1)
(ROOT/'HUONG_DAN.html').write_text(html,encoding='utf-8')
print('Created offline guild guide and two settings illustrations')
