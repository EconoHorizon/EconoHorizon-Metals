"""Generate a fresh Persian price card with no network or external assets."""
from PIL import Image, ImageDraw, ImageFont, features
from io import BytesIO
from pathlib import Path
from datetime import datetime
import math

FA=str.maketrans('0123456789','۰۱۲۳۴۵۶۷۸۹')
MONTHS='فروردین اردیبهشت خرداد تیر مرداد شهریور مهر آبان آذر دی بهمن اسفند'.split()

def jalali(g):
    gy,gm,gd=g.year,g.month,g.day
    gdm=[0,31,59,90,120,151,181,212,243,273,304,334]
    gy2=gy+1 if gm>2 else gy
    days=355666+365*gy+(gy2+3)//4-(gy2+99)//100+(gy2+399)//400+gd+gdm[gm-1]
    jy=-1595+33*(days//12053)
    days%=12053
    jy+=4*(days//1461)
    days%=1461
    if days>365:
        jy+=(days-1)//365
        days=(days-1)%365
    jm=1+days//31 if days<186 else 7+(days-186)//30
    jd=1+days%31 if days<186 else 1+(days-186)%30
    return f'{jd} {MONTHS[jm-1]} {jy}'.translate(FA)

def render(sections,now,preview=False):
    if not features.check('raqm'):
        raise RuntimeError('RTL shaping unavailable')
    W=1080
    active=[s for s in sections if s['rows']]
    H=289+sum(117+79*len(s['rows'])+20 for s in active)+155
    im=Image.new('RGB',(W,H),'#101C2D')
    d=ImageDraw.Draw(im)
    for y in range(H):
        f=max(0,1-y/1000)
        d.line((0,y,W,y),fill=(int(13+9*f),int(22+12*f),int(36+13*f)))
    ar='/usr/share/fonts/truetype/noto/NotoSansArabic-{}.ttf'
    en='/usr/share/fonts/truetype/dejavu/DejaVuSans{}.ttf'
    def font(size,bold,rtl):
        path=ar.format('Bold' if bold else 'Regular')
        if not rtl or not Path(path).exists(): path=en.format('-Bold' if bold else '')
        return ImageFont.truetype(path,size)
    def t(x,y,s,size=30,color='#F5F7FC',bold=False,rtl=True,anchor='rm'):
        d.text((x,y),s,font=font(size,bold,rtl),fill=color,anchor=anchor,direction='rtl' if rtl else 'ltr',language='fa' if rtl else 'en')
    def rr(b,r,fill,outline=None,width=1):d.rounded_rectangle(b,r,fill=fill,outline=outline,width=width)
    def ln(a,b,fill,width=1):d.line([a,b],fill=fill,width=width)
    rr((64,56,150,142),23,'#D6B66C')
    for i,h in enumerate([20,34,49]):rr((84+i*15,113-h,94+i*15,113),3,'#172230')
    ln((83,107),(129,72),'#172230',4)
    d.polygon([(129,72),(117,76),(128,85)],fill='#172230')
    t(173,78,'ECONOHORIZON',36,'#F1F4F9',True,False,'lm')
    t(175,116,'M E T A L S',22,'#D6B66C',False,False,'lm')
    if preview:
        rr((807,55,1016,107),26,'#263444',outline='#405165')
        t(992,81,'پیش‌نمایش',23,'#E6C97F',True)
    t(1016,185,'نبض بازار فلزات',48,'#FFFFFF',True)
    t(1016,235,jalali(now)+'، ساعت '+now.strftime('%H:%M').translate(FA)+' به وقت ایران',25,'#A7B4C7')
    ln((64,270),(1016,270),'#36485C',2)
    def icon(cx,cy,label):
        kind='silver' if 'نقره' in label else 'copper' if 'مس' in label else 'iron' if any(k in label for k in ('آهن','آلومینیوم','فولاد','میلگرد','نفت')) else 'usd' if 'تتر' in label or 'دلار آزاد' in label else 'gold'
        a,b={'gold':('#D8B66A','#F2D993'),'silver':('#AAB8C8','#E2E9F0'),'copper':('#B87250','#E6AB7C'),'iron':('#708499','#AEC1D1'),'usd':('#357E76','#78D5BE')}[kind]
        d.ellipse((cx-22,cy-22,cx+22,cy+22),fill='#263444',outline=a,width=2)
        if kind=='usd':t(cx,cy,'$',26,b,True,False,'mm')
        elif kind=='gold':
            d.ellipse((cx-13,cy-13,cx+13,cy+13),fill=a,outline=b,width=2)
            d.ellipse((cx-8,cy-8,cx+8,cy+8),outline=b,width=2)
        else:
            d.polygon([(cx-13,cy+7),(cx-8,cy-7),(cx+9,cy-7),(cx+15,cy+7)],fill=a)
            ln((cx-8,cy-7),(cx+9,cy-7),b,3)
    y=289
    for s in active:
        title=s['title'][2:].strip()
        domestic='ایران' in title
        derived='معادل' in title
        unit='تومان، برآورد خام' if derived else 'تومان' if domestic else 'دلار بر بشکه، روزانه' if 'انرژی' in title else 'دلار، نرخ با تأخیر'
        rows=s['rows']
        bottom=y+117+79*len(rows)
        rr((64,y,1016,bottom),27,'#142335','#314359',2)
        rr((984,y+25,990,y+66),3,'#D6B66C')
        t(960,y+39,title,32,'#F5F7FC',True)
        t(86,y+40,s.get('basis',unit) if derived else unit,19 if derived else 22,'#A7B4C7',False,True,'lm')
        ln((86,y+72),(994,y+72),'#314359')
        t(993,y+88,'دارایی',19,'#95A6BB')
        t(555,y+88,'قیمت',19,'#95A6BB',False,True,'mm')
        for cx,heading in [(390,'۱۵ دقیقه'),(255,'روزانه'),(128,'هفتگی')]:
            t(cx,y+88,heading,18,'#95A6BB',False,True,'mm')
        for i,(label,q,digits,is_derived) in enumerate(rows):
            yy=y+107+i*79
            if i%2==0:rr((76,yy,1004,yy+76),12,'#1A2B3E')
            name,_,u=label.partition(' / ')
            if not u and 'اونس' in name:u='هر اونس'
            elif u=='گرم':u='هر گرم'
            elif u=='عدد':u='هر عدد'
            elif u=='کیلو':u='هر کیلوگرم'
            elif u=='تومان' or u=='دلار':u='هر واحد'
            elif u=='تن متریک':u='هر تن'
            elif u=='بشکه':u='هر بشکه'
            p=q.get('price')
            status=q.get('status','نامشخص')
            short='قدیمی' if 'قدیمی' in status else 'بازار بسته' if status=='بسته' else 'بازار باز' if status=='باز' else '۲۴ ساعته' if '۲۴' in status else 'برآورد' if is_derived else 'نرخ روزانه' if q.get('date_only') else 'وضعیت نامشخص'
            if q.get('source')=='Tala.ir': short='سایت طلا'
            icon(966,yy+38,label)
            t(928,yy+17,name,26,'#F1F4F9',True)
            t(928,yy+40,(u+'، ' if u else '')+(short if p is not None else 'ناموجود'),17,'#FFB28F' if short=='قدیمی' else '#9BABBF')
            if p is not None:
                source_time=q.get('time')
                try:
                    ts=datetime.fromisoformat(str(source_time).replace('Z','+00:00'))
                    if q.get('date_only'): stamp=ts.strftime('%Y/%m/%d')
                    else:
                        if ts.tzinfo is None: raise ValueError()
                        stamp=ts.astimezone(now.tzinfo).strftime('%m/%d %H:%M')
                    t(928,yy+61,'زمان منبع',15,'#9BABBF')
                    t(819,yy+61,stamp,14,'#9BABBF',False,False,'rm')
                except (ValueError,TypeError):
                    t(928,yy+61,'زمان منبع نامشخص',15,'#9BABBF')
            price=f'{p:,.{digits}f}' if p is not None else '—'
            t(555,yy+37,price,30 if len(price)<13 else 25,'#F1F4F9' if p is not None else '#8192A6',True,False,'mm')
            for cx,field in [(390,'pct_15m'),(255,'pct'),(128,'pct_week')]:
                delta=q.get(field)
                if p is None or delta is None or is_derived:
                    t(cx,yy+37,'—',23,'#8192A6',True,False,'mm')
                else:
                    delta=round(delta,2)
                    color,bg=('#72DDB3','#193B3B') if delta>0 else ('#FF929C','#402D3B') if delta<0 else ('#A7B4C7','#273747')
                    rr((cx-54,yy+18,cx+54,yy+56),17,bg)
                    t(cx,yy+37,f'{delta:+.2f}%' if delta else '0.00%',18,color,True,False,'mm')
        y=bottom+20
    t(1016,y+15,'خط تیره یعنی داده یا درصد تغییر ناموجود است',20,'#A7B4C7')
    t(1016,y+49,'زمان منبع: ماه و روز میلادی، ساعت ایران',19,'#A7B4C7')
    t(1016,y+80,'روزانه: تغییر منبع یا ۲۴ ساعت، هفتگی: حدود ۷ روز',18,'#A7B4C7')
    t(1016,y+116,'پیش‌نمایش، انتشار نشده' if preview else 'بررسی هر ۱۵ دقیقه',20,'#D6B66C',True)
    t(65,y+116,'@EconoHorizon_Metals',19,'#9BAEC1',False,False,'lm')
    out=BytesIO()
    im.save(out,format='PNG',optimize=True)
    return out.getvalue()
