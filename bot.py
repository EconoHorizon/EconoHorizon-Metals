"""EconoHorizon Metals — preview by default; no secrets in output."""
import os, json, math, sys, uuid, csv, io
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from html import escape, unescape
import re
from datetime import datetime, timezone, timedelta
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
        if t.tzinfo is None: return t.date().isoformat() if len(str(value))==10 else "زمان منبع نامشخص"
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

def oil_prices():
    # EIA public daily spot assessments via FRED, not a live futures feed.
    start=(datetime.now(timezone.utc)-timedelta(days=30)).date().isoformat()
    url="https://fred.stlouisfed.org/graph/fredgraph.csv?"+urlencode({"id":"DCOILBRENTEU,DCOILWTICO","cosd":start})
    req=Request(url,headers={"User-Agent":"EconoHorizonMetals/1.0"})
    with urlopen(req,timeout=18) as response:
        return parse_oil(response.read().decode("utf-8-sig"))

def parse_oil(raw):
    rows=list(csv.DictReader(io.StringIO(raw)))
    out={}
    for symbol in ("DCOILBRENTEU","DCOILWTICO"):
        points=[]
        for row in rows:
            p=positive(row.get(symbol))
            try: day=datetime.fromisoformat(row.get("observation_date") or row.get("DATE") or "").date()
            except ValueError: continue
            if p is not None: points.append((day,p))
        points.sort()
        if not points: continue
        day,p=points[-1]
        q=quote(p,change(p,points[-2][1]) if len(points)>1 else None,day.isoformat(),"نرخ روزانه","EIA/FRED")
        q["date_only"]=True
        target=day-timedelta(days=7)
        candidates=[(d,v) for d,v in points[:-1] if abs((d-target).days)<=2]
        if candidates: q["pct_week"]=change(p,min(candidates,key=lambda x:abs((x[0]-target).days))[1])
        out[symbol]=q
    return out

def apply_history(sections, now, path):
    # Store only observed prices, never credentials. Keep a little over one week.
    now=now.timestamp()
    path=Path(path)
    try: history=json.loads(path.read_text())
    except (OSError,ValueError): history={}
    if not isinstance(history,dict): history={}
    for section in sections:
        for label,q,_,derived in section["rows"]:
            if derived or q.get("date_only") or not q.get("price") or "قدیمی" in q.get("status",""): continue
            key=json.dumps([section["title"],label,q.get("source")],ensure_ascii=False)
            values=history.get(key,[])
            values=[v for v in values if isinstance(v,list) and len(v)==3 and isinstance(v[0],(int,float)) and now-9*86400<=v[0]<now and positive(v[1])] if isinstance(values,list) else []
            periods=[("pct_15m",900,300),("pct_week",7*86400,5400)]
            if q.get("source")=="Tala.ir" and q.get("pct") is None: periods.append(("pct",86400,3600))
            for field,period,tolerance in periods:
                candidates=[v for v in values if abs(v[0]-(now-period))<=tolerance]
                if candidates:
                    prev=min(candidates,key=lambda v:abs(v[0]-(now-period)))
                    if field!="pct_15m" or (q.get("time") and prev[2] and q["time"]!=prev[2]) or (not q.get("time") and q["price"]!=prev[1]):
                        q[field]=change(q["price"],prev[1])
            values.append([now,q["price"],q.get("time")])
            history[key]=values[-1100:]
    # Prune keys that disappeared as well.
    history={k:[v for v in vs if isinstance(v,list) and len(v)==3 and isinstance(v[0],(int,float)) and now-9*86400<=v[0]<=now] for k,vs in history.items() if isinstance(vs,list)}
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(history,ensure_ascii=False,separators=(",",":")))
    temp.replace(path)

# Only crawl ordinary public price pages; /ajax/ is disallowed by Tala.ir robots.txt.
TALA_PAGES={"gram18":"18k","coin_full":"sekke-jad","coin_half":"sekke-nim","coin_quarter":"sekke-rob","usdt":"usdt"}
PERSIAN_DIGITS=str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩","01234567890123456789")

def tala_parse_price(document, symbol):
    # The published rate box has the literal heading آخرین قیمت and a following h3.
    # Do not mistake unrelated snippets, a timestamp, or another coin for a price.
    titles=re.findall(r"<(?:title|h1)\b[^>]*>(.*?)</(?:title|h1)>",document,re.I|re.S)
    if symbol=="usdt" and not any("تتر" in unescape(t) or "USDT" in t.upper() for t in titles):
        return None
    match=re.search(r'<h2\b[^>]*>\s*آخرین قیمت\s*</h2>\s*</div>\s*<div\b[^>]*>\s*<h3\b[^>]*>\s*([^<>]+)\s*</h3>',document,re.I|re.S)
    if not match: return None
    raw=unescape(match[1]).strip().translate(PERSIAN_DIGITS).replace(",","").replace("٬","").replace("٫",".")
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?",raw): return None
    return positive(raw)

def tala_public_prices():
    def fetch(item):
        symbol,slug=item
        try:
            req=Request("https://www.tala.ir/price/"+slug,headers={"User-Agent":"EconoHorizonMetals/1.0"})
            with urlopen(req,timeout=12) as res:
                document=res.read(1000000).decode("utf-8",errors="replace")
            return symbol,tala_parse_price(document,symbol)
        except Exception as e:
            print("Tala.ir",symbol,"unavailable",type(e).__name__,file=sys.stderr)
            return symbol,None
    with ThreadPoolExecutor(max_workers=2) as pool:
        return dict(pool.map(fetch,TALA_PAGES.items()))

def prefer_tala(candidate, reference):
    # Pages do not label the price unit. Only use a quote when a same-unit
    # proven domestic reference corroborates it; never take abs(negative).
    p=positive(candidate)
    ref=positive(reference.get("price"))
    if not p or not ref or abs(p/ref-1)>0.12:
        return reference
    # Page-wide update time is not a traceable timestamp for each individual asset.
    return quote(p,None,None,"نرخ اعلامی؛ زمان منبع نامشخص","Tala.ir")

def collect():
    local=safe("Talasanj",talasanj)
    global_=safe("Goldprice",goldprice)
    # Exchange and crypto data are opt-in until publication rights are confirmed.
    nb=safe("Nobitex",nobitex) if os.getenv("NOBITEX_APPROVED")=="true" or os.getenv("MODE")=="preview" else {}
    cg=safe("CoinGecko",coingecko) if os.getenv("COINGECKO_APPROVED")=="true" or os.getenv("MODE")=="preview" else {}
    al=safe("Metal Sentinel",aluminum)
    return local, global_, nb, cg, al, safe("EIA/FRED",oil_prices), safe("Tala.ir",tala_public_prices)

def build(local, global_, nb, cg, al=None, oil=None, tala=None, card=None):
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
        line(label,prefer_tala((tala or {}).get(sym),localq(sym)))
    line("دلار آزاد تهران / تومان",localq("usd"))
    # No domestic wholesale feed has been approved for these metals.
    for label in ["نقره ۹۹۹ / گرم","مس کاتد / کیلو","میلگرد / کیلو","تیرآهن / کیلو","شمش فولاد / کیلو"]:
        line(label,quote(None))
    t=nb.get("stats",{}).get("usdt-rls",{})
    rls=positive(t.get("latest"))
    usdt=quote(rls/10 if rls else None,t.get("dayChange"),None,market(not t["isClosed"]) if isinstance(t.get("isClosed"),bool) else "نامشخص","Nobitex")
    usdt=prefer_tala((tala or {}).get("usdt"),usdt)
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
    for label in ["سنگ‌آهن / تن متریک","فولاد / تن متریک"]:
        line(label,quote(None),2)
    section("🛢️ انرژی جهانی","دلار بر بشکه؛ آخرین نرخ روزانه EIA")
    for sym,label in [("DCOILBRENTEU","نفت برنت / بشکه"),("DCOILWTICO","نفت وست تگزاس / بشکه")]:
        line(label,(oil or {}).get(sym,quote(None)),2)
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
        if card is not None: card[-1]["basis"]=rate_label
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
        lines.append(escape(name)+" • "+escape(source)+" • "+escape(readable))
        if when!="زمان منبع نامشخص": lines.append(ltr(when))
        else: lines.append("زمان منبع نامشخص")
    lines.extend(["— یعنی درصد تغییر در دسترس نیست.",
        "فلزات: تغییر نسبت به بسته‌شدن قبلی؛ تتر: تغییر روزانه منبع.",
        "معادل تومانی بدون اجرت، مالیات و حباب.",
        "",
        '<a href="https://talasanj.info">قیمت‌ها از طلاسنج</a>  |  <a href="https://goldprice.dev">Goldprice.dev</a>',
    ])
    if any(source=="Tala.ir" for source,_,_ in details): lines.append('<a href="https://www.tala.ir/">Tala.ir</a>')
    if usdt["price"] and usdt.get("source")=="Nobitex": lines.append('<a href="https://nobitex.ir">Nobitex</a>')
    if dollar["price"]: lines.append('<a href="https://www.coingecko.com/en/api">Data provided by CoinGecko</a>')
    if any(q.get("price") for q in (oil or {}).values()): lines.append('<a href="https://www.eia.gov/petroleum/prices/">EIA</a> / <a href="https://fred.stlouisfed.org/">FRED</a>')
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
    # Required compact attribution, without the previous explanatory caption.
    links=re.findall(r'<a href="[^"]+">[^<]+</a>',message)
    return " | ".join(links)+"\n"+CHANNEL

def main():
    mode=os.getenv("MODE","preview")
    if mode not in ("preview","send","edit"): raise RuntimeError("Invalid mode")
    card=[]
    message=build(*collect(),card=card)
    history_path=os.getenv("PRICE_HISTORY_PATH")
    if history_path: apply_history(card,datetime.now(timezone.utc),history_path)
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

