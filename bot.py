"""EconoHorizon Metals — preview by default; no secrets in output."""
import os, json, math, sys, uuid
from html import escape, unescape
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen
from urllib.parse import urlencode

TEHRAN = ZoneInfo("Asia/Tehran")
CHANNEL = "@EconoHorizon_Metals"
OZ_G = 31.1034768
LB_PER_TON = 2204.62262185

def num(x):
    try:
        if isinstance(x, bool): return None
        n = float(x)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError): return None

def positive(x):
    n = num(x)
    return n if n is not None and n > 0 else None

def change(p, prev):
    a, b = positive(p), positive(prev)
    return (a/b-1)*100 if a and b else None

def request(url, headers=None, data=None):
    req = Request(url, data=data, headers={"User-Agent":"EconoHorizonMetals/1.0", "Accept":"application/json", **(headers or {})})
    with urlopen(req, timeout=18) as response:
        return json.load(response)

def safe(name, fn):
    try: return fn()
    except Exception as e:
        print(f"{name}: unavailable ({type(e).__name__})", file=sys.stderr)
        return {}

def timestamp(value):
    if not value: return "زمان منبع نامشخص"
    try:
        t = datetime.fromisoformat(str(value).replace("Z","+00:00"))
        if t.tzinfo is None: return "زمان منبع نامشخص"
        return t.astimezone(TEHRAN).strftime("%Y-%m-%d %H:%M")
    except (ValueError,TypeError): return "زمان منبع نامشخص"

def market(value):
    return "باز" if value is True else "بسته" if value is False else "نامشخص"

def quote(p, pct=None, time=None, status="نامشخص", source=""):
    return {"price":positive(p), "pct":num(pct), "time":time, "status":status, "source":source}

def talasanj():
    key=os.getenv("TALASANJ_KEY","").strip()
    if not key and os.getenv("MODE") != "preview": return {}
    headers={"X-Client-Name":"EconoHorizon Metals", "X-Client-Url":"https://t.me/EconoHorizon_Metals"}
    if key: headers["Authorization"]="Bearer "+key
    return request("https://talasanj.info/api/v1/prices?unit=toman", headers)

def goldprice():
    key=os.getenv("GOLDPRICE_API_KEY","").strip()
    headers={"Authorization":"Bearer "+key} if key else {}
    return request("https://api.goldprice.dev/v1/prices?include=stats",headers)

def nobitex():
    # Public read-only market statistics; never sends an order.
    return request("https://apiv2.nobitex.ir/market/stats?srcCurrency=usdt&dstCurrency=rls")

def aluminum():
    key=os.getenv("METAL_SENTINEL_KEY","").strip()
    if not key: return {}
    host="metal-sentinel.p.rapidapi.com"
    return request("https://"+host+"/api/metal-quote?symbol=AL&currency=USD",{"X-RapidAPI-Key":key,"X-RapidAPI-Host":host})

def coingecko():
    key=os.getenv("COINGECKO_API_KEY","").strip()
    if not key: return {}
    return request("https://api.coingecko.com/api/v3/simple/price?ids=tether&vs_currencies=usd&include_24hr_change=true&include_last_updated_at=true",{"x-cg-demo-api-key":key})

def collect():
    local=safe("Talasanj",talasanj)
    global_=safe("Goldprice",goldprice)
    # Exchange and crypto data are opt-in until publication rights are confirmed.
    nb=safe("Nobitex",nobitex) if os.getenv("NOBITEX_APPROVED")=="true" or os.getenv("MODE")=="preview" else {}
    cg=safe("CoinGecko",coingecko) if os.getenv("COINGECKO_APPROVED")=="true" or os.getenv("MODE")=="preview" else {}
    al=safe("Metal Sentinel",aluminum)
    return local, global_, nb, cg, al

def build(local, global_, nb, cg, al=None, card=None):
    now=datetime.now(TEHRAN).strftime("%Y/%m/%d  |  %H:%M")
    LRI, PDI = "\u2066", "\u2069"
    def ltr(value):
        return LRI + escape(str(value)) + PDI
    def bold(value):
        return "<b>"+escape(str(value))+"</b>"
    lines=["📊 <b>EconoHorizon Metals</b>",f"🕒 ایران: {ltr(now)}"]
    missing=[]
    details={}
    def section(title, note=""):
        if missing:
            lines.append("▫️ ناموجود: "+escape("، ".join(missing)))
            missing.clear()
        if card is not None: card.append({"title":title,"note":note,"rows":[]})
        lines.extend(["",bold(title)])
        if note: lines.append(escape(note))
    def fmt(x, decimals):
        return f"{x:,.{decimals}f}"
    def line(label, q, decimals=0, derived=False):
        p=q.get("price")
        if card is not None: card[-1]["rows"].append((label,q,decimals,derived))
        if p is None:
            missing.append(label)
            return
        c=q.get("pct")
        if c is not None: c=round(c,2); c=0.0 if c==0 else c
        arrow="—" if c is None else ("🟢" if c>0 else "🔴" if c<0 else "⚪")+ (f" {c:+.2f}%" if c else " 0.00%")
        warning=" ⚠️" if q.get("status")=="قدیمی/مشکوک" else ""
        lines.append(escape(label)+warning)
        lines.append(f"{LRI}<b>{fmt(p,decimals)}</b>  |  {escape(arrow)}{PDI}" if not derived else f"{LRI}<b>{fmt(p,decimals)}</b>{PDI}")
        if not derived:
            k=(q.get("source",""),q.get("status","نامشخص"),timestamp(q.get("time")))
            details.setdefault(k,[]).append(label.split(" / ")[0])
    section("🇮🇷 بازار ایران", "قیمت‌ها به تومان")
    def localq(sym):
        row=local.get("prices",{}).get(sym,{})
        p=positive(row.get("price"))
        if row.get("unit","toman") not in ("toman",None): p=None
        c=num(row.get("change_pct"))
        return quote(p,c if c is not None else change(p,row.get("prev_close")),row.get("updated_at",local.get("updated_at")),market(row.get("market_open",local.get("market_open"))),"Talasanj")
    for sym,label in [("gram18","طلای ۱۸ عیار / گرم"),("coin_full","سکه امامی / عدد"),("coin_half","نیم‌سکه / عدد"),("coin_quarter","ربع‌سکه / عدد")]:
        line(label,localq(sym))
    # No domestic wholesale feed has been approved for these metals.
    for label in ["نقره ۹۹۹ / گرم","مس / کیلو","آهن / کیلو"]:
        line(label,quote(None))
    t=nb.get("stats",{}).get("usdt-rls",{})
    rls=positive(t.get("latest"))
    usdt=quote(rls/10 if rls else None,t.get("dayChange"),None,market(not t["isClosed"]) if isinstance(t.get("isClosed"),bool) else "نامشخص","Nobitex")
    line("تتر / تومان",usdt)
    section("🌐 بازار جهانی", "قیمت‌ها به دلار • نرخ نقدی با تأخیر")
    quotes={}
    for sym, label, unit, factor, digits in [("XAU","اونس طلا","troy_ounce",1,2),("XAG","اونس نقره","troy_ounce",1,4),("HG","مس / تن متریک","pound",LB_PER_TON,2)]:
        row=next((x for x in global_.get("symbols",[]) if x.get("symbol")==sym and x.get("quote_currency")=="USD" and x.get("contract_type")=="spot" and x.get("unit")==unit),{})
        p=positive(row.get("price"))
        c=change(p,row.get("prev_close_price"))
        if c is None: c=num(row.get("chp"))
        status="قدیمی/مشکوک" if row.get("is_stale") is True else "آخرین نرخ منبع؛ وضعیت بازار نامشخص"
        q=quote(p*factor if p else None,c,row.get("computed_at"),status,"goldprice.dev")
        quotes[sym]=q
        line(label,q,digits)
    a=next((x for x in (al or {}).get("results",[]) if x.get("symbol")=="AL" and x.get("currency")=="USD" and x.get("unit")=="POUND"),{})
    a_price=positive(a.get("mid"))
    a_time=a.get("originalTime")
    aq=quote(a_price*LB_PER_TON if a_price else None,a.get("changePercentage"),a_time,"وضعیت بازار نامشخص؛ تغییر اعلامی منبع","Metal Sentinel")
    quotes["AL"]=aq
    if os.getenv("METAL_SENTINEL_KEY"): line("آلومینیوم / تن متریک",aq,2)
    cr=cg.get("tether",{})
    dt=None
    try: dt=datetime.fromtimestamp(cr["last_updated_at"],timezone.utc).isoformat()
    except (KeyError,ValueError,OverflowError,TypeError): pass
    dollar=quote(cr.get("usd"),cr.get("usd_24h_change"),dt,"بازار ۲۴ ساعته","CoinGecko")
    line("تتر / دلار",dollar,4)
    # Explicitly derived values, never passed off as Iranian physical-market quotes.
    section("🧮 معادل تومانی جهانی", "برآورد خام؛ نه قیمت بازار ایران")
    rate=usdt["price"]
    usd=dollar["price"]
    rate_label="نرخ تتر/دلار"
    if rate and usd and t.get("isClosed") is False:
        rate=rate/usd
    else:
        rate=localq("usd")["price"]
        rate_label="نرخ دلار تهران از طلاسنج"
    if rate:
        lines.append("مبنای تبدیل: "+escape(rate_label))
        for sym,label,factor in [("XAU","طلای ۱۸ عیار / گرم",0.75/OZ_G),("XAG","نقره ۹۹۹ / گرم",0.999/OZ_G),("HG","مس / کیلو",1/1000),("AL","آلومینیوم / کیلو",1/1000)]:
            if sym=="AL" and not os.getenv("METAL_SENTINEL_KEY"): continue
            q=quotes[sym]
            # Do not publish a derived number from an explicitly stale source.
            value=q["price"]*rate*factor if q["price"] and q["status"]!="قدیمی/مشکوک" and q["time"] else None
            line(label,quote(value,None,q["time"],"برآورد"),derived=True)
    else:
        lines.append("▫️ تبدیل قیمت: نرخ معتبر ارز در دسترس نیست")
    section("ℹ️ وضعیت و منابع")
    for (source,status,when), names in details.items():
        name="، ".join(names)
        readable="وضعیت نامشخص" if status=="آخرین نرخ منبع؛ وضعیت بازار نامشخص" else status
        lines.append(escape(name)+" • "+escape(readable))
        if when!="زمان منبع نامشخص": lines.append(ltr(when))
        else: lines.append("زمان منبع نامشخص")
    lines.extend(["— یعنی درصد تغییر در دسترس نیست.",
        "فلزات: تغییر نسبت به بسته‌شدن قبلی؛ تتر: تغییر روزانه منبع.",
        "معادل تومانی بدون اجرت، مالیات و حباب.",
        "",
        '<a href="https://talasanj.info">قیمت‌ها از طلاسنج</a>  |  <a href="https://goldprice.dev">Goldprice.dev</a>',
    ])
    if usdt["price"]: lines.append('<a href="https://nobitex.ir">Nobitex</a>')
    if dollar["price"]: lines.append('<a href="https://www.coingecko.com">CoinGecko</a>')
    if aq["price"]: lines.append('<a href="https://metal-sentinel.com">Metal Sentinel</a>')
    lines.extend(["","🔄 بررسی هر ۱۵ دقیقه (ممکن است با تأخیر باشد)",CHANNEL])
    return "\n".join(lines)

def publish(message, photo=None, caption=None):
    token=os.getenv("TELEGRAM_BOT_TOKEN","").strip()
    mid=os.getenv("TELEGRAM_MESSAGE_ID","").strip()
    mode=os.getenv("MODE","preview")
    if os.getenv("PUBLISH_ENABLED")!="true" or not token:
        raise RuntimeError("Publication disabled or token missing")
    if mode=="edit" and not mid.isdecimal():
        raise RuntimeError("Message ID missing; no new post sent")
    method="editMessageText" if mode=="edit" else "sendMessage"
    payload={"chat_id":CHANNEL,"text":message,"parse_mode":"HTML","link_preview_options":{"is_disabled":True}}
    if mode=="edit": payload["message_id"]=int(mid)
    headers={"Content-Type":"application/json"}
    data=json.dumps(payload,ensure_ascii=False).encode()
    if mode=="send" and photo is not None:
        method="sendPhoto"
        boundary="----EconoHorizon"+uuid.uuid4().hex
        chunks=[]
        for key,value in {"chat_id":CHANNEL,"caption":caption,"parse_mode":"HTML"}.items():
            chunks.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode())
        chunks.append(f'--{boundary}\r\nContent-Disposition: form-data; name="photo"; filename="metals.png"\r\nContent-Type: image/png\r\n\r\n'.encode()+photo+b"\r\n")
        chunks.append(f'--{boundary}--\r\n'.encode())
        data=b"".join(chunks)
        headers={"Content-Type":"multipart/form-data; boundary="+boundary}
    try:
        result=request("https://api.telegram.org/bot"+token+"/"+method,headers,data)
    except Exception:
        raise RuntimeError("Telegram request failed; token and URL withheld") from None
    if not result.get("ok"): raise RuntimeError("Telegram rejected the request")
    print("Telegram message_id:",result["result"]["message_id"])

def photo_caption(message):
    # Keep clickable attribution and compact source times outside the image.
    links=re.findall(r'<a href="[^"]+">[^<]+</a>',message)
    basis=next((x for x in message.splitlines() if x.startswith("مبنای تبدیل: ")), "")
    return ("<b>EconoHorizon Metals</b>\n"
        "نرخ‌ها ممکن است با تأخیر باشند. زمان و وضعیت منبع روی تصویر درج شده است. "
        "تغییر فلزات نسبت به بسته‌شدن قبلی و تتر طبق تغییر روزانه منبع است. "
        "معادل تومانی صرفاً برآورد خام، بدون اجرت، مالیات و حباب است.\n"
        +(basis+"\n" if basis else "")+" | ".join(links)+"\n"+CHANNEL)

def main():
    mode=os.getenv("MODE","preview")
    if mode not in ("preview","send","edit"): raise RuntimeError("Invalid mode")
    card=[]
    message=build(*collect(),card=card)
    photo=None
    if mode in ("preview","send"):
        try:
            from card import render
            photo=render(card,datetime.now(TEHRAN),preview=(mode=="preview"))
            if mode=="preview":
                with open("metals-preview.png","wb") as f: f.write(photo)
        except Exception as e:
            print("Image unavailable, text fallback:",type(e).__name__,file=sys.stderr)
            if mode=="preview": raise
    if mode=="preview": print(unescape(re.sub(r"<[^>]*>","",message)))
    else:
        if not os.getenv("TALASANJ_KEY"): raise RuntimeError("Talasanj key required for publication")
        publish(message,photo,photo_caption(message))

if __name__=="__main__": main()

