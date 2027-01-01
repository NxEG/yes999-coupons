import json,os,re,glob,html,shutil
R=os.path.dirname(os.path.abspath(__file__));os.chdir(R)
S=json.load(open('data/site.json'));B=S['base_url'];UP=S['updated']
E=html.escape
NAV=[('/','الرئيسية'),('/noon-sa/','نون السعودية'),('/noon-ae/','نون الإمارات'),('/namshi-sa/','نمشي السعودية'),('/namshi-ae/','نمشي الإمارات'),('/blog/','المدونة')]
CL={'howto':'شرح الاستخدام','noon':'عروض نون','namshi':'أزياء نمشي','prices':'أسعار محدّثة','guides':'مقارنات وأدلة'}
HUBS={
'noon-sa':('كود خصم نون السعودية','noon','السعودية','https://www.noon.com/saudi-ar/','نون السعودية'),
'noon-ae':('كود خصم نون الإمارات','noon','الإمارات','https://www.noon.com/uae-ar/','نون الإمارات'),
'namshi-sa':('كود خصم نمشي السعودية','namshi','السعودية','https://www.namshi.com/saudi-ar/','نمشي السعودية'),
'namshi-ae':('كود خصم نمشي الإمارات','namshi','الإمارات','https://www.namshi.com/uae-ar/','نمشي الإمارات'),
}
def url(p):return B+p
DATE_FILE='data/page_dates.json'
PINS_FILE='data/related_pins.json'
import json as _json
import datetime as _dt
PINS=_json.load(open(PINS_FILE,encoding='utf-8')) if __import__('os').path.exists(PINS_FILE) else {'ar':{},'en':{}}
try: DATES=json.load(open(DATE_FILE,encoding='utf-8'))
except Exception: DATES={}
from scripts.content import DATE_IN_TEXT
import datetime,hashlib,re,os
TODAY=datetime.date.today().isoformat()
CARD=re.compile(r'(<h2>(?:مقالات ذات صلة|Related guides)</h2>)?<div class="pcg">.*?</div></article>|(<h2>(?:مقالات ذات صلة|Related guides)</h2>)?<div class="pcg">.*?</div>\s*$',re.S)
def article_body(body):
    """The article itself, without the related-article cards.

    A card shows another article's title, so editing that title rewrote the card on
    every page that linked it and moved eight dates on 24 Dec 2026 for no reader-visible
    reason. lastmod is what a crawler uses to decide when to come back; spending it on a
    card is spending it on nothing. So the hash covers the article, not its neighbours.
    """
    return CARD.sub('',body)
def _date_free(text):
    """Strip the date lines before hashing: a date is not content.

    Stamping the visible line from dateModified changed the body, so this hash moved and
    dateModified jumped to the build day - a date-only fix moving the date it was fixing.
    scripts/check_mod.py and check_sitemaps.py both hash the published text with the dates
    removed; this is the same rule on the source side.
    """
    for pat in DATE_IN_TEXT:
        text=pat.sub('',text)
    return text

def stamp(path,title,desc,body,default=None):
    """Remember the date a page's own content last changed, so sitemap lastmod
    only moves when the page really changes (the global footer date is excluded)."""
    h=hashlib.sha256((title+'\n'+desc+'\n'+_date_free(article_body(body))).encode('utf-8')).hexdigest()
    if os.environ.get('MIGRATE_HASHES')=='1':
        rec=DATES.setdefault(path,{'h':h,'d':default or TODAY})
        rec['h']=h
        return rec['d']
    rec=DATES.get(path)
    if not rec:
        DATES[path]={'h':h,'d':default or TODAY}
    elif not rec.get('h'):
        rec['h']=h
    elif rec['h']!=h:
        rec['h']=h; rec['d']=TODAY
    return DATES[path]['d']
def jl(o):return '<script type="application/ld+json">'+json.dumps(o,ensure_ascii=False)+'</script>'
LOGO='<svg viewBox="0 0 32 32" fill="none" stroke="var(--pr)" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><rect x="6" y="6" width="20" height="20" rx="2"/><rect x="6" y="6" width="20" height="20" rx="2" transform="rotate(45 16 16)"/><path d="M12 16.5l3 3 5.5-6"/></svg>'
ARM={1:'يناير',2:'فبراير',3:'مارس',4:'أبريل',5:'مايو',6:'يونيو',7:'يوليو',8:'أغسطس',9:'سبتمبر',10:'أكتوبر',11:'نوفمبر',12:'ديسمبر'}
def ard(iso):
    y,m,d=iso.split('-');return f'{int(d)} {ARM[int(m)]} {y}'
PM=json.load(open('data/posts_meta.json',encoding='utf-8'))
PG=json.load(open('data/pages_meta.json',encoding='utf-8'))
def hero(slug,alt):
    return f'<figure class="hero-img"><img src="{B}/assets/posts/{slug}.webp" srcset="{B}/assets/posts/{slug}-600.webp 600w, {B}/assets/posts/{slug}.webp 1200w" sizes="(min-width:900px) 800px, 100vw" width="1200" height="630" alt="{E(alt)}" fetchpriority="high" decoding="async"></figure>'
def codecard(ds):
    return f'<div class="codecard"><div class="cc-t"><span class="cc-k">كود الخصم</span><bdi class="code cc-code">YES999</bdi><span class="cc-h">الصقه في خانة القسيمة بالسلة، وقارن إجمالي سلتك قبل الدفع.</span></div><button class="btn lg" data-copy type="button">انسخ الكود</button></div>'
def postcard(slug,eager=False):
    m=PM.get(slug,{})
    img=f'<img src="{B}/assets/posts/{slug}-600.webp" srcset="{B}/assets/posts/{slug}-600.webp 600w, {B}/assets/posts/{slug}.webp 1200w" sizes="(min-width:900px) 360px, 92vw" width="600" height="315" alt="{E(m.get("card_alt",m.get("alt","")))}"'+(' fetchpriority="high"' if eager else ' loading="lazy" decoding="async"')+'>'
    t=E(TITLES[slug])
    return f'<article class="pc"><a class="pc-i" href="{B}/blog/{slug}/">{img}</a><div class="pc-b"><h3><a href="{B}/blog/{slug}/">{t}</a></h3><p>{E(m.get("blurb",""))}</p></div></article>'

def rels(items, cur, n=5, lang='ar'):
    """Related guides chosen so every article is linked from other articles, not just the index."""
    by0={x['slug']:x for x in items}
    pin=PINS.get(lang,{}).get(cur['slug'])
    if pin:
        picked=[by0[x] for x in pin if x in by0]
        if len(picked)>=3: return picked[:n]
    slugs=[x['slug'] for x in items]
    i=slugs.index(cur['slug'])
    same=[x['slug'] for x in items if x.get('cluster')==cur.get('cluster') and x['slug']!=cur['slug']]
    m=len(slugs)
    out=[]
    for step in (5,11,23,7,13,17,29):
        if len(out)>=3: break
        c=slugs[(i+step)%m]
        if c!=cur['slug'] and c not in out: out.append(c)
    if same:
        k=i%len(same)
        for c in (same[k:]+same[:k]):
            if len(out)>=n: break
            if c not in out: out.append(c)
    by={x['slug']:x for x in items}
    return [by[x] for x in out[:n]]

def pcgrid(slugs,eager_first=False):
    return '<div class="pcg">'+''.join(postcard(x,eager_first and i==0) for i,x in enumerate(slugs))+'</div>'
def faqschema(inner):
    def plain(x):return html.unescape(re.sub(r'<[^>]+>','',x)).strip()
    fs=[(plain(a),plain(b)) for a,b in re.findall(r'<details><summary>(.*?)</summary><p>(.*?)</p></details>',inner,re.S)]
    if not fs:return None
    return {"@context":"https://schema.org","@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in fs]}
EN_PREFIX='/en'
UI={
 'ar':{
  'nav':[('/','الرئيسية'),('/noon-sa/','نون السعودية'),('/noon-ae/','نون الإمارات'),('/namshi-sa/','نمشي السعودية'),('/namshi-ae/','نمشي الإمارات'),('/blog/','المدونة')],
  'skip':'انتقل إلى المحتوى','theme':'تبديل الوضع الفاتح والداكن','menu':'القائمة','navaria':'القائمة الرئيسية',
  'logoaria':'YES999 الرئيسية','copy':'انسخ الكود','home':'الرئيسية','bcrumb':'breadcrumb',
  'blurb':'دليل مستقل لاستخدام كود الخصم YES999 في نون ونمشي بالسعودية والإمارات. غير تابع لنون أو نمشي.',
  'fs':'المتاجر','fg':'الأدلة','fa':'عن الموقع',
  'fl':[('/noon-sa/','نون السعودية'),('/noon-ae/','نون الإمارات'),('/namshi-sa/','نمشي السعودية'),('/namshi-ae/','نمشي الإمارات'),('/saudi-arabia-coupons/','كوبون السعودية'),('/uae-coupons/','كوبون الإمارات'),('/noon/','أدلة نون'),('/namshi/','أدلة نمشي')],
  'gl':[('/how-to-use/','طريقة الاستخدام'),('/best-discount-code/','أفضل كود خصم'),('/working-discount-code/','كود خصم شغال'),('/coupon/','كوبون خصم'),('/blog/','المدونة'),('/faq/','الأسئلة الشائعة'),('/methodology/','منهجيتنا'),('/noon-first-order/','كود أول طلب'),('/namshi-first-order/','كود أول طلب في نمشي'),('/namshi-sizes/','مقاسات نمشي'),('/namshi-size-chart/','جدول مقاسات نمشي')],
  'al':[('/about/','من نحن'),('/author/','الكاتب'),('/disclosure/','الإفصاح'),('/privacy/','الخصوصية'),('/contact/','اتصل بنا')],
  'ftn':'قد نحصل على عمولة عند الشراء عبر الروابط دون تكلفة إضافية عليك. آخر تحديث للموقع: ',
  'cc_k':'كود الخصم','cc_d':'آخر تحديث: ','cc_h':'الصقه في خانة القسيمة بالسلة، وقارن إجمالي سلتك قبل الدفع.',
  'cta_p':'<strong>كود الخصم <bdi class="code">YES999</bdi></strong><br>الصقه في خانة القسيمة في السلة قبل الدفع، وقارن الإجمالي قبل التأكيد.',
  'store_n':'نون السعودية','store_nu':'نون الإمارات','store_m':'نمشي السعودية','store_mu':'نمشي الإمارات',
  'shop':'تسوق من ','faqh':'أسئلة شائعة','rel':'مقالات ذات صلة','meta':'آخر تحديث','toc':'محتوى المقال',
  'disc':'إفصاح: قد نحصل على عمولة عند الشراء عبر روابطنا دون تكلفة إضافية عليك. الأسعار والعروض تتغير باستمرار، تحقق دائماً من السعر النهائي في صفحة المتجر قبل الدفع.',
  'switch':'English','switcharia':'Read this page in English','sbar_store':'اختر المتجر','og':'ar_AR','lang':'ar','dir':'rtl',
 },
 'en':{
  'nav':[('/','Home'),('/noon-sa/','Noon Saudi Arabia'),('/noon-ae/','Noon UAE'),('/namshi-sa/','Namshi Saudi Arabia'),('/namshi-ae/','Namshi UAE'),('/blog/','Guides')],
  'skip':'Skip to content','theme':'Toggle light and dark mode','menu':'Menu','navaria':'Main menu',
  'logoaria':'YES999 home','copy':'Copy code','home':'Home','bcrumb':'breadcrumb',
  'blurb':'An independent guide to using the YES999 discount code on Noon and Namshi in Saudi Arabia and the UAE. Not affiliated with Noon or Namshi.',
  'fs':'Stores','fg':'Guides','fa':'About',
  'fl':[('/noon-sa/','Noon Saudi Arabia'),('/noon-ae/','Noon UAE'),('/namshi-sa/','Namshi Saudi Arabia'),('/namshi-ae/','Namshi UAE'),('/saudi-arabia-coupons/','Saudi Arabia coupons'),('/uae-coupons/','UAE coupons'),('/noon/','Noon guides'),('/namshi/','Namshi guides')],
  'gl':[('/how-to-use/','How to use the code'),('/best-discount-code/','Best discount code'),('/working-discount-code/','A code that works'),('/coupon/','Coupon or promo code'),('/blog/','All guides'),('/faq/','FAQ'),('/methodology/','Our method'),('/noon-first-order/','Noon first order'),('/namshi-first-order/','Namshi first order'),('/namshi-sizes/','Namshi sizes'),('/namshi-size-chart/','Namshi size chart')],
  'al':[('/about/','About'),('/disclosure/','Affiliate disclosure'),('/privacy/','Privacy'),('/contact/','Contact')],
  'ftn':'We may earn a commission on purchases made through our links, at no extra cost to you. Site last updated: ',
  'cc_k':'Discount code','cc_d':'Last updated: ','cc_h':'Paste it in the coupon field in your cart, then compare your basket total before paying.',
  'cta_p':'<strong>Discount code <bdi class="code">YES999</bdi></strong><br>Paste it in the coupon field in your cart before checkout, and compare the total before confirming.',
  'store_n':'Noon Saudi Arabia','store_nu':'Noon UAE','store_m':'Namshi Saudi Arabia','store_mu':'Namshi UAE',
  'shop':'Shop ','faqh':'Frequently asked questions','rel':'Related guides','meta':'Last updated','toc':'Contents',
  'disc':'Disclosure: we may earn a commission when you buy through our links, at no extra cost to you. Prices and offers change constantly, so always check the final price on the store page before paying.',
  'switch':'عربي','switcharia':'اقرأ هذه الصفحة بالعربية','sbar_store':'Choose store','og':'en_US','lang':'en','dir':'ltr',
 },
}
TODAY=__import__('datetime').datetime.now().strftime('%Y-%m-%d')
STORE_PATHS={'/','/noon-sa/','/noon-ae/','/namshi-sa/','/namshi-ae/'}
def _verify_ar():
    """The code's own date, labelled, or no date at all when none is recorded."""
    if VERIFIED:
        return ('<span class="ct-v">آخر تحقّق من الأكواد: '
                '<bdi class="ct-verified" data-ct-verified>%s</bdi></span>' % ard(VERIFIED))
    return '<span class="ct-v">الأكواد متحقّقة</span>'


def _verify_en():
    if VERIFIED:
        return ('<span class="ct-v">Codes last checked: '
                '<bdi class="ct-verified" data-ct-verified>%s</bdi></span>' % ard_en(VERIFIED))
    return '<span class="ct-v">Codes checked</span>'


def codetoday(lang='ar',iso=None):
    if lang=='en':
        return f'<div class="codetoday"><span class="ct-k">The YES999 code today</span><bdi class="code ct-code">YES999</bdi><button class="btn" data-copy type="button">Copy code</button><span class="ct-d">Paste it in the coupon field in your cart; the terms show before you pay</span>{_verify_en()}</div>'
    return f'<div class="codetoday"><span class="ct-k">كود YES999 النهاردة</span><bdi class="code ct-code">YES999</bdi><button class="btn" data-copy type="button">انسخ الكود</button><span class="ct-d">الصقه في خانة القسيمة بالسلة، والشروط تظهر لك قبل الدفع</span>{_verify_ar()}</div>'
ENM={1:'January',2:'February',3:'March',4:'April',5:'May',6:'June',7:'July',8:'August',9:'September',10:'October',11:'November',12:'December'}
def ard_en(iso):
    y,m,d=iso.split('-');return f'{int(d)} {ENM[int(m)]} {y}'

# The visible "last updated" line and dateModified are one fact printed twice. On 28 Dec 2026
# six pages printed 1 December while their JSON-LD said 24 or 10 December: the visible date was
# a literal typed into the body, dateModified came from the record. This stamps the line from
# the field, and scripts/check_visible_dates.py fails the deploy when they disagree.
META_AR=re.compile(r'(<p class="meta">[^<]*آخر تحديث[^<]*<bdi>)[^<]*(</bdi>)')
META_EN=re.compile(r'(<p class="meta">[^<]*Last updated[^<]*<bdi>)[^<]*(</bdi>)')
def stamp_meta(html, iso, lang='ar'):
    if not iso:
        return html
    pat=META_AR if lang=='ar' else META_EN
    text=ard(iso) if lang=='ar' else ard_en(iso)
    return pat.sub(lambda m: m.group(1)+text+m.group(2), html, count=1)
def fill_tokens(text, slug, lang='ar'):
    if not text:
        return text
    if '«checked»' in text:
        text=text.replace('«checked»',checked_line(slug,lang))
    if '«readdate»' in text:
        text=text.replace('«readdate»',read_date(slug,lang))
    return text

def page(path,title,desc,body,schema=(),og='website',extra_head='',img=None,imgalt=None,sbar=None,stampkey=None,stampdate=None,lang='ar',ar_path=None):
    U=UI[lang]
    canon=url(path)
    ap=ar_path if ar_path else path
    ar_u=url(ap)
    en_u=url(EN_PREFIX+ap) if (lang=='en' or ap in EN_EXISTS) else None
    if lang=='en': alt=f'<link rel="alternate" hreflang="ar" href="{ar_u}"><link rel="alternate" hreflang="en" href="{canon}"><link rel="alternate" hreflang="x-default" href="{ar_u}">'
    elif en_u: alt=f'<link rel="alternate" hreflang="ar" href="{canon}"><link rel="alternate" hreflang="en" href="{en_u}"><link rel="alternate" hreflang="x-default" href="{canon}">'
    else: alt=f'<link rel="alternate" hreflang="ar" href="{canon}"><link rel="alternate" hreflang="x-default" href="{canon}">'
    sw=''
    if lang=='en': sw=f'<a class="ibtn lang" href="{ar_u}" hreflang="ar" lang="ar" aria-label="{E(U["switcharia"])}">{U["switch"]}</a>'
    elif en_u: sw=f'<a class="ibtn lang" href="{en_u}" hreflang="en" lang="en" aria-label="{E(U["switcharia"])}">{U["switch"]}</a>'
    _ids={x.get('@id') for x in schema if isinstance(x,dict)}
    # The site node is written once, in Arabic. On an English page it must carry the language of
    # the page it sits on, or the WebSite node says "ar" on 89 English pages and Google reads
    # them as Arabic. The BlogPosting beside it was already right, which is how this stayed
    # hidden: one node in the graph disagreed with the rest.
    schema=[x for x in (ORG,WS) if x['@id'] not in _ids]+list(schema)
    # Whatever built the WebSite node, it must carry the language of the page it sits on. A
    # page that supplies its own copy would otherwise slip past a fix applied at the source.
    for _x in schema:
        if isinstance(_x, dict) and _x.get('@type') == 'WebSite':
            _x = _x
            _x['inLanguage'] = U['lang']
    # every page carries a date, or the freshness guard never asks about it
    if not any(isinstance(x,dict) and 'dateModified' in x for x in schema):
        schema.append({"@context":"https://schema.org","@type":"WebPage","@id":canon+"#webpage","url":canon,"name":title,"dateModified":DATES.get(path,{}).get('d',UP),"inLanguage":U['lang']})
    sch=''.join(jl(x) for x in schema)
    pre=EN_PREFIX if lang=='en' else ''
    sb=('' if sbar=='none' else (sbar.replace('{{B}}',B).replace('{{P}}',pre) if sbar else f'<a class="btn ghost" href="{B}{pre}/#stores">{U["sbar_store"]}</a>'))
    ogi=img or (B+'/assets/og.png')
    ogx=f'<meta property="og:image" content="{ogi}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
    ogx+=f'<meta property="og:image:alt" content="{E(imgalt or title)}">'
    if imgalt:ogx+=f'<meta property="og:image:type" content="image/jpeg">'
    def keep(items):
        return [(h,t) for h,t in items if lang!='en' or h in EN_EXISTS]
    nav=''.join(f'<a href="{B}{pre}{h}">{t}</a>' for h,t in keep(U['nav']))
    def fg(items):return ''.join(f'<a href="{B}{pre}{h}">{t}</a>' for h,t in keep(items))
    def fcol(label,items):
        x=fg(items)
        return f'<nav aria-label="{E(label)}"><h2>{label}</h2>{x}</nav>' if x else ''
    ft_cols=fcol(U['fs'],U['fl'])+fcol(U['fg'],U['gl'])+fcol(U['fa'],U['al'])
    dt=ard_en if lang=='en' else ard
    h=f'''<!doctype html><html lang="{U['lang']}" dir="{U['dir']}" data-theme="light"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{canon}">
{alt}
<meta name="robots" content="index,follow,max-image-preview:large"><meta name="theme-color" content="#fffdf7">
<meta property="og:type" content="{og}"><meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{canon}"><meta property="og:locale" content="{U['og']}"><meta property="og:site_name" content="YES999">
{ogx}<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{ogi}"><link rel="icon" href="{B}/assets/favicon.svg" type="image/svg+xml">
<script>try{{var t=localStorage.getItem('theme');if(t){{document.documentElement.setAttribute('data-theme',t);var m=document.querySelector('meta[name=theme-color]');if(m)m.setAttribute('content',t==='dark'?'#121110':'#fffdf7')}}}}catch(e){{}}</script>
<link rel="preload" href="{B}/assets/fonts/tajawal-700.woff2" as="font" type="font/woff2" crossorigin><link rel="preload" href="{B}/assets/fonts/tajawal-400.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{B}/assets/fonts.css"><link rel="stylesheet" href="{B}/assets/style.css">{extra_head}{sch}</head><body>
<a class="skip" href="#main">{U['skip']}</a>
<header class="hd"><div class="w"><a class="logo" href="{B}{pre}/" aria-label="{E(U['logoaria'])}">{LOGO}<span>YES<b>999</b></span></a>
<nav class="nav" id="nav" aria-label="{E(U['navaria'])}">{nav}</nav>
<div style="display:flex;gap:8px">{sw}<button class="ibtn" data-theme-toggle aria-label="{E(U['theme'])}" type="button"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg></button><button class="ibtn burger" data-burger aria-expanded="false" aria-controls="nav" aria-label="{E(U['menu'])}" type="button"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg></button></div></div></header>
<main id="main">{body}</main>
<div class="sbar" id="sbar"><span><bdi class="code">YES999</bdi></span><button class="btn" data-copy type="button">{U['copy']}</button>{sb}</div>
<footer class="ft"><div class="w"><div class="ftg"><div class="ftb"><a class="logo" href="{B}{pre}/" aria-label="YES999">{LOGO}<span>YES<b>999</b></span></a><p>{U['blurb']}</p></div>
{ft_cols}</div>
<p class="ftn">{U['ftn']}<bdi>{dt(SITE_UPD)}</bdi></p></div></footer>
<div id="live" class="sr" aria-live="polite"></div>
<script src="{B}/assets/app.js" defer></script></body></html>'''
    d=os.path.join(OUT,path.strip('/'));os.makedirs(d,exist_ok=True)
    h=h.replace('__WEB3FORMS_KEY__',S.get('web3forms_key','__WEB3FORMS_KEY__'))
    open(os.path.join(d,'index.html'),'w',encoding='utf-8').write(h)
    stamp(path,title,desc,stampkey if stampkey is not None else body,stampdate)
def crumbs(items,last=None,lang='ar'):
    U=UI[lang]
    h=f'<nav class="crumbs w" aria-label="{U["bcrumb"]}">'+' › '.join(f'<a href="{B}{p}">{E(t)}</a>' if p else E(t) for p,t in items)+'</nav>'
    n=len(items)
    s={"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":i+1,"name":((last or t) if i==n-1 else t),"item":url(p) if p else None} for i,(p,t) in enumerate(items)]}
    for e in s['itemListElement']:
        if e['item'] is None:del e['item']
    return h,s
def faqs(fs,lang='ar'):
    h=f'<h2>{UI[lang]["faqh"]}</h2>'+''.join(f'<details><summary>{E(q)}</summary><p>{E(a)}</p></details>' for q,a in fs)
    s={"@context":"https://schema.org","@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in fs]}
    return h,s
ORG_ID=B+"/#org";WS_ID=B+"/#website"
ORG={"@context":"https://schema.org","@type":"Organization","@id":ORG_ID,"name":"YES999","url":B+"/","logo":{"@type":"ImageObject","url":B+"/assets/logo-512.png","width":512,"height":512},"description":"دليل مستقل لكود الخصم YES999 في نون ونمشي بالسعودية والإمارات"}
WS={"@context":"https://schema.org","@type":"WebSite","@id":WS_ID,"name":"YES999 كود خصم","url":B+"/","inLanguage":"ar","publisher":{"@id":ORG_ID}}
def cta(store=None):
    return '<div class="cta-inline"><p><strong>كود الخصم <bdi class="code">YES999</bdi></strong><br>الصقه في خانة القسيمة في السلة قبل الدفع، وقارن الإجمالي قبل التأكيد.</p><button class="btn" data-copy type="button">انسخ الكود</button></div>'
def store_links(st):
    L=[]
    if st in('noon','both'):L+=[('نون السعودية','https://www.noon.com/saudi-ar/'),('نون الإمارات','https://www.noon.com/uae-ar/')]
    if st in('namshi','both'):L+=[('نمشي السعودية','https://www.namshi.com/saudi-ar/'),('نمشي الإمارات','https://www.namshi.com/uae-ar/')]
    return ''.join(f'<a class="btn ghost" href="{u}" rel="sponsored nofollow noopener" target="_blank">تسوق من {t}</a>' for t,u in L)
# Fixed, declared price bands. Not computed from the spread of the day's prices: a band
# that moves when a price moves is the same problem as a sentence that does. Declared here,
# per article, so the table column and the reader see the same rule every day.
PRICE_BANDS = {
    'noon-phone-prices': [(1000, 'أقل من 1,000', 'under 1,000'),
                          (2000, '1,000 إلى 2,000', '1,000 to 2,000'),
                          (3000, '2,000 إلى 3,000', '2,000 to 3,000'),
                          (None, 'أكثر من 3,000', 'above 3,000')],
    'namshi-shoe-prices': [(200, 'أقل من 200', 'under 200'),
                           (400, '200 إلى 400', '200 to 400'),
                           (None, 'أكثر من 400', 'above 400')],
    'noon-lego-prices': [(100, 'أقل من 100', 'under 100'),
                         (250, '100 إلى 250', '100 to 250'),
                         (None, 'أكثر من 250', 'above 250')],
    'namshi-perfume-prices': [(100, 'أقل من 100', 'under 100'),
                              (400, '100 إلى 400', '100 to 400'),
                              (None, 'أكثر من 400', 'above 400')],
    'namshi-kids-clothing-prices': [(50, 'أقل من 50', 'under 50'),
                                    (120, '50 إلى 120', '50 to 120'),
                                    (None, 'أكثر من 120', 'above 120')],
    'noon-small-appliance-prices': [(100, 'أقل من 100', 'under 100'),
                                    (400, '100 إلى 400', '100 to 400'),
                                    (None, 'أكثر من 400', 'above 400')],
}

def _num(cell):
    t = re.sub(r'[^0-9.]', '', cell)
    try:
        return float(t)
    except ValueError:
        return None

def band_cell(slug, price, lang='ar'):
    bands = PRICE_BANDS.get(slug)
    if not bands:
        return ''
    if price is None:
        return '—'
    for limit, ar, en in bands:
        if limit is None or price < limit:
            return ar if lang == 'ar' else en
    return ''

# When the price table was actually read. The visible line is rendered from the read records
# themselves (max read_at for that article), never from a date written in the markdown: a
# stamped time that comes from the template would reassure a reader while the numbers under
# it are older than it claims. A price page with no record stops the build.
READS = _json.load(open('data/price-reads.json', encoding='utf-8'))['reads'] if __import__('os').path.exists('data/price-reads.json') else []
AR_MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
EN_MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']

def read_stamps(slug):
    stamps = sorted(r['read_at'] for r in READS if r.get('article') == slug and r.get('read_at'))
    if not stamps:
        raise SystemExit('FAIL: %s has no read record with a read_at in data/price-reads.json. '
                         'Record the read; the build will not invent a time.' % slug)
    # One shape for every stamp. The record holds three: aware timestamps from the writer,
    # bare 'YYYY-MM-DDTHH:MM' from an earlier path, and rows with no read_at at all whose day
    # comes from 'date'. Mixing them raised "can't subtract offset-naive and offset-aware
    # datetimes" and took the whole build down, which stopped the site publishing on 29 Dec
    # 2026. A stamp with no offset is read as Cairo time, which is where these reads happen.
    out = []
    for x in stamps:
        d = _dt.datetime.fromisoformat(x)
        if d.tzinfo is None:
            d = d.replace(tzinfo=_dt.timezone(_dt.timedelta(hours=2)))
        out.append(d)
    return out

def read_date(slug, lang='ar'):
    d = read_stamps(slug)[0]
    if lang == 'ar':
        return '%d %s %d' % (d.day, AR_MONTHS[d.month - 1], d.year)
    return '%d %s %d' % (d.day, EN_MONTHS[d.month - 1], d.year)

STALE_HOURS = 48
MAX_AGE_DAYS = 7


def row_read_at(cells, lang='ar'):
    """When this row's own price was last read.

    The table used to carry one stamp for the whole page, taken from the oldest read in the
    article. That was honest about the stalest row and dishonest about every other one: on
    28 Dec 2026 eight rows were re-read and eight were not, and the single stamp said the
    whole table was 28 Dec. Each row now states its own read, matched by the product link it
    carries, so a row that was not re-read cannot borrow a neighbour's date.
    """
    m = re.search(r'\((https://www\.(?:noon|namshi)\.com[^)]+)\)', ' '.join(cells))
    if not m:
        return '—'
    stamps = [r['read_at'] for r in READS if r.get('url') == m.group(1) and r.get('read_at')]
    if not stamps:
        return '—'
    d = _dt.datetime.fromisoformat(max(stamps))
    if d.tzinfo is None:
        d = d.replace(tzinfo=_dt.timezone(_dt.timedelta(hours=2)))
    months = AR_MONTHS if lang == 'ar' else EN_MONTHS
    head = '%d %s %d' % (d.day, months[d.month - 1], d.year)
    head += ' — %02d:%02d' % (d.hour, d.minute) if lang == 'ar' else ', %02d:%02d' % (d.hour, d.minute)
    # Past 48 hours the row says so in its own cell. A reader who is told the number was read
    # on a given day can weigh it; a reader told nothing reads a two-day-old price as today's.
    # BUILD_NOW exists for one reason: the 48-hour warning cannot be tested by waiting for the
    # clock. A build with BUILD_NOW set renders the page as it will look at that moment, so the
    # warning path is proven before it is needed rather than discovered in production.
    _now = _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=2)))
    _forced = __import__('os').environ.get('BUILD_NOW')
    if _forced:
        _now = _dt.datetime.fromisoformat(_forced)
        if _now.tzinfo is None:
            _now = _now.replace(tzinfo=_dt.timezone(_dt.timedelta(hours=2)))
    # The clock is part of the input, so it is written down. Without this, the 48-hour
    # warning made the build a function of the time of day: the rows read on 30 December
    # crossed the threshold at 12:00 on 1 January, so the committed bytes (built at 11:38)
    # could not be reproduced by the deploy's own rebuild at 12:35, and check_build_reproduces
    # failed the deploy. data/build_now.json is the clock this build used; the reproduce
    # check replays it, so the same source gives the same bytes whenever it is run.
    if not _forced:
        _stamp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'build_now.json')
        try:
            os.makedirs(os.path.dirname(_stamp), exist_ok=True)
            with open(_stamp, 'w', encoding='utf-8') as fh:
                fh.write(__import__('json').dumps({'now': _now.isoformat()}, indent=0) + '\n')
        except OSError:
            pass
    age_h = (_now - d).total_seconds() / 3600.0
    # A row with no price has no price that can go stale. "السعر ممكن يكون اتغيّر" on a row that
    # shows "— غير متاح" is a warning about a number that is not there. What the reader needs is
    # when we last looked, so that is what the cell says - and it is re-read weekly rather than
    # daily (scripts/refresh_prices.py), which is why it can be a week old without lying.
    no_price = bool(cells) and str(cells[0]).strip().startswith('—')
    if no_price:
        if lang == 'ar':
            return 'مفيش سعر متاح — آخر محاولة: %s' % head
        return 'No price available — last checked %s' % head
    if age_h > STALE_HOURS:
        # The row keeps its own date and says what that date measures: when the price was last
        # checked. "آخر تحديث" alone could be read as "this page was updated", which is not what
        # happened - the page was rebuilt and the price was not re-read.
        if lang == 'ar':
            return 'آخر قراءة: %s — السعر ممكن يكون اتغيّر' % head
        return 'Last read: %s — the price may have changed' % head
    # One shape for every row: the same label, the same order, the same meaning. Before this
    # a fresh row was a bare date and an old one wore a different label with a warning, so the
    # reader saw two formats in one column and had to work out which was which (30 Dec 2026).
    if lang == 'ar':
        return 'آخر قراءة: %s' % head
    return 'Last read: %s' % head

def checked_line(slug, lang='ar'):
    """The line says the OLDEST read in the table, not the newest.

    On 27 Dec 2026 three Namshi rows were read at 12:59 and five at 13:12; printing 13:12
    told the reader the whole table was that fresh, which it was not. The oldest read is the
    binding one. A spread of more than an hour is printed as a range, so the line never
    claims more freshness than the stalest row has.
    """
    stamps = read_stamps(slug)
    first, last = stamps[0], stamps[-1]
    fmt = ('%d %s %d — %02d:%02d' if lang == 'ar' else '%d %s %d, %02d:%02d')
    months = AR_MONTHS if lang == 'ar' else EN_MONTHS
    def one(d):
        return fmt % (d.day, months[d.month - 1], d.year, d.hour, d.minute)
    if (last - first).total_seconds() > 3600:
        if lang == 'ar':
            return 'آخر فحص للسعر: من %s إلى %s' % (one(first), one(last))
        return 'Price last checked: between %s and %s' % (one(first), one(last))
    head = 'آخر فحص للسعر: ' if lang == 'ar' else 'Price last checked: '
    return head + one(first)

def sort_price_rows(html):
    """Sort a price table's rows by the price in the first cell, at build time."""
    def one(m):
        inner = m.group(1)
        rows = re.findall(r'<tr>.*?</tr>', inner, re.S)
        if len(rows) < 3:
            return m.group(0)
        head = [r for r in rows if '<th' in r]
        body = [r for r in rows if '<th' not in r]
        def key(r):
            c = re.search(r'<td>([^<]*)</td>', r)
            t = re.sub(r'[^0-9.]', '', c.group(1)) if c else ''
            try:
                return float(t)
            except ValueError:
                return 1e18
        if not body or sum(1 for r in body if key(r) < 1e17) < 3:
            return m.group(0)
        return '<table>' + ''.join(head) + ''.join(sorted(body, key=key)) + '</table>'
    return re.sub(r'<table>(.*?)</table>', one, html, flags=re.S)

def md(txt,st,slug_for_bands=None,lang='ar'):
    if '«checked»' in txt:
        txt=txt.replace('«checked»',checked_line(slug_for_bands,lang))
    if '«readdate»' in txt:
        txt=txt.replace('«readdate»',read_date(slug_for_bands,lang))
    out=[];fl=[];inl=False;toc=[]
    def cl():
        nonlocal inl
        if inl:out.append('</ul>');inl=False
    for ln in txt.split('\n'):
        ln=ln.rstrip()
        if not ln:cl();continue
        if ln.startswith('## '):
            cl();t=ln[3:];i=len(toc)+1;toc.append((i,t));out.append(f'<h2 id="s{i}">{E(t)}</h2>')
        elif ln.startswith('### '):cl();out.append(f'<h3>{E(ln[4:])}</h3>')
        elif ln.startswith('- '):
            if not inl:out.append('<ul>');inl=True
            out.append(f'<li>{inline(ln[2:])}</li>')
        elif ln.startswith('|'):
            cl();cells=[c.strip() for c in ln.strip('|').split('|')]
            if set(''.join(cells))<=set('-: '):continue
            if not out or not out[-1].startswith('<tr') and not out[-1]=='<table>':
                if not (out and out[-1].startswith('<tr')):out.append('<table>')
            tag='th' if out[-1]=='<table>' else 'td'
            if tag=='td' and any(c in ('«band»','«perpiece»','«perml»','«readat»') for c in cells):
                pv=_num(cells[0]) if cells else None
                def unit(kind):
                    if pv is None:
                        return '—'
                    if kind=='«perpiece»':
                        q=None
                        for c in cells[1:]:
                            t=c.strip()
                            if t.isdigit():
                                q=float(t); break
                        return ('%.3f' % (pv/q)).replace('.', '.') if q else '—'
                    m=re.search(r'(\d+)\s*(?:ml|مل)', ' '.join(cells))
                    if not m:
                        return '—'
                    ml=float(m.group(1))
                    return '%.2f' % (pv/ml) if ml else '—'
                cells=[band_cell(slug_for_bands,pv,lang) if c=='«band»'
                       else unit(c) if c in ('«perpiece»','«perml»')
                       else row_read_at(cells,lang) if c=='«readat»' else c for c in cells]
            out.append('<tr>'+''.join(f'<{tag}>{inline(c)}</{tag}>' for c in cells)+'</tr>')
        elif ln.startswith('::cta'):cl();out.append(cta(st))
        elif ln.startswith('::stores'):cl();out.append('<p>'+store_links(st)+'</p>')
        elif ln.startswith('::faq '):
            q,a=ln[6:].split('|',1);fl.append((q.strip(),a.strip()))
        else:
            cl();out.append(f'<p>{inline(ln)}</p>')
        if out and out[-1].startswith('<tr') and False:pass
    cl()
    s='\n'.join(out)
    # close tables
    s=re.sub(r'((?:<tr>.*?</tr>\n?)+)',lambda m:m.group(1)+'</table>',s)
    return sort_price_rows(s),fl,toc
def inline(t):
    t=E(t)
    t=re.sub(r'\*\*(.+?)\*\*',r'<strong>\1</strong>',t)
    t=re.sub(r'\[(.+?)\]\((.+?)\)',lambda m:f'<a href="{(m.group(2) if m.group(2).startswith("http") else B+m.group(2))}"'+(' rel="nofollow noopener" target="_blank"' if m.group(2).startswith('http') else '')+f'>{m.group(1)}</a>',t)
    return t
def parse(f):
    raw=open(f,encoding='utf-8').read();hd,body=raw.split('\n---\n',1);m={}
    for l in hd.strip().split('\n'):
        k,v=l.split(':',1);m[k.strip()]=v.strip()
    return m,body
OUT='docs.new'
shutil.rmtree(OUT, ignore_errors=True)
shutil.copytree('assets',OUT+'/assets');open(OUT+'/.nojekyll','w').write('')
arts=[]
for f in sorted(glob.glob('content/articles/*.md')):
    m,b=parse(f);m['slug']=os.path.basename(f)[:-3];m['b']=b;arts.append(m)
arts.sort(key=lambda a:(a['date'],a['slug']),reverse=True)
TITLES={a['slug']:a.get('seo',a['title']) for a in arts}
EN_EXISTS=set(['/'])
EN_STATIC=json.load(open('content/en/pages.json',encoding='utf-8')) if os.path.exists('content/en/pages.json') else []
for r in EN_STATIC: EN_EXISTS.add(r['path'])
EN_ARTS=[]
for f in sorted(glob.glob('content/en/articles/*.md')):
    m,b=parse(f);m['slug']=os.path.basename(f)[:-3];m['b']=b;EN_ARTS.append(m);EN_EXISTS.add('/blog/'+m['slug']+'/')
EN_ARTS.sort(key=lambda a:(a['date'],a['slug']),reverse=True)
if EN_ARTS: EN_EXISTS.add('/blog/')
# The footer prints one date for the whole site, so it is the newest dateModified anywhere in
# the tree - computed from the same fields that fill dateModified, never typed. Until 28 Dec
# 2026 it was the literal S['updated'] (2026-12-01) on all 222 pages while dateModified ran to
# 2026-12-28, so every page told the reader 1 December and the crawler December 28.
SITE_UPD=max([UP]+[v.get('d','') for v in DATES.values() if v.get('d')])
# The code card's date is not the page's date: it is when the codes were last checked, which
# lives in data/price-reads.json. Until 28 Dec 2026 the card printed the page date under no
# label, so ten pages showed two dates and a reader could not tell which was which.
try:
    _READS=json.load(open('data/price-reads.json',encoding='utf-8'))['reads']
except Exception:
    _READS=[]
VERIFIED=max([r.get('date') for r in _READS if r.get('date')] or [None], key=lambda x: x or '')
urls=['/','/blog/','/how-to-use/','/faq/','/methodology/','/about/','/author/','/disclosure/','/privacy/','/contact/']+[f'/{h}/' for h in HUBS]
for a in arts:
    p=f"/blog/{a['slug']}/";urls.append(p);st=a.get('store','both')
    cl=a.get('crumb',a['title'])
    cr=[('/','الرئيسية'),(None,cl)] if a.get('flat')=='1' else [('/','الرئيسية'),('/blog/','المدونة'),(None,cl)]
    bc,bs=crumbs(cr,a.get('crumbschema',a['title']))
    sch=[bs,{"@context":"https://schema.org","@type":"BlogPosting","headline":a['title'],"description":fill_tokens(a['desc'],a['slug'],'ar'),"datePublished":a['date'],"dateModified":a.get('mod',a['date']),"inLanguage":"ar","mainEntityOfPage":url(p),"image":[B+"/assets/og.png"],"isPartOf":{"@id":WS_ID},"author":{"@id":ORG_ID},"publisher":{"@id":ORG_ID}}]
    if a.get('raw')=='1':
        fs=faqschema(a['b'])
        if fs:sch.append(fs)
        pm=PM.get(a['slug'],{})
        if pm:sch[1]['image']=[B+f"/assets/posts/{a['slug']}.jpg"]
        if a.get('schema'):sch[1]['@type']=a['schema']
        if a.get('h1'):sch[1]['headline']=a['h1']
        _rel=rels(arts,a,lang='ar')
        _rl=('<h2>مقالات ذات صلة</h2>'+pcgrid([x['slug'] for x in _rel])) if _rel else ''
        _seo=fill_tokens(a.get('seo',a['title']),a['slug'],'ar')+' | YES999'
        _dsc=fill_tokens(a['desc'],a['slug'],'ar')
        # one field: the date the page's own content last changed (data/page_dates.json), used
        # for the visible line, dateModified and the sitemap alike. It used to be two - the
        # visible line and dateModified from posts_meta `mod`, the footer and lastmod from the
        # record - and on 29 Dec 2026 the record moved to 29 while every page still printed 28.
        _d=stamp(p,_seo,_dsc,a['b'],default=a.get('mod',a['date']))
        sch[1]['dateModified']=_d
        _rawbody=stamp_meta(a['b'].strip().replace('{{B}}',B),_d,'ar')
        h=f'''{bc}<article class="post"><h1>{E(a.get('h1',a['title']))}</h1>{_rawbody}{_rl}</article>'''
        page(p,_seo,_dsc,h,sch,'article',img=(B+f"/assets/posts/{a['slug']}.jpg" if pm else None),imgalt=pm.get('alt'),sbar=pm.get('sbar'),stampkey=a['b'],stampdate=_d);continue
    body,fl,toc=md(a['b'],st,a['slug'],'ar')
    fh=''
    if fl:
        fh,fs=faqs(fl);sch.append(fs)
    tc='<details class="toc"><summary>محتوى المقال</summary><ol>'+''.join(f'<li><a href="#s{i}">{E(t)}</a></li>' for i,t in toc)+'</ol></details>' if len(toc)>3 else ''
    rel=rels(arts,a,lang='ar')
    rl='<h2>مقالات ذات صلة</h2>'+pcgrid([x['slug'] for x in rel]) if rel else ''
    _seo=fill_tokens(a.get('seo',a['title']),a['slug'],'ar')+' | YES999'
    _dsc=fill_tokens(a['desc'],a['slug'],'ar')
    mdte=stamp(p,_seo,_dsc,a['b'],default=a.get('mod',a['date']))
    sch[1]['dateModified']=mdte
    pm=PM.get(a['slug'],{})
    if pm:sch[1]['image']=[B+f"/assets/posts/{a['slug']}.jpg"]
    h=f'''{bc}<article class="post"><h1>{E(a.get('h1',a['title']))}</h1><p class="meta">{CL[a['cluster']]} · آخر تحديث <bdi>{ard(mdte)}</bdi></p>{hero(a['slug'],pm.get('alt',''))}{codecard(ard(VERIFIED))}{tc}{body}{cta(st)}{fh}{rl}
<p class="disc-line">إفصاح: قد نحصل على عمولة عند الشراء عبر روابطنا دون تكلفة إضافية عليك. الأسعار والعروض تتغير باستمرار، تحقق دائماً من السعر النهائي في صفحة المتجر قبل الدفع.</p></article>'''
    page(p,_seo,_dsc,h,sch,'article',img=(B+f"/assets/posts/{a['slug']}.jpg" if pm else None),imgalt=pm.get('alt'),sbar=pm.get('sbar'),stampkey=a['b'],stampdate=mdte)
urls+=['/best-discount-code/','/working-discount-code/','/coupon/','/noon/','/namshi/','/saudi-arabia-coupons/','/uae-coupons/']
if '/blog/noon-new-customer-code/' in urls:
    urls.remove('/blog/noon-new-customer-code/');urls.append('/blog/noon-new-customer-code/')
# blog index
items=pcgrid([a['slug'] for a in arts],True)
bc,bs=crumbs([('/','الرئيسية'),(None,'المدونة')])
il={"@context":"https://schema.org","@type":"ItemList","itemListElement":[{"@type":"ListItem","position":i+1,"url":url(f"/blog/{a['slug']}/")} for i,a in enumerate(arts)]}
page('/blog/','مدونة كود الخصم: أدلة وأسعار وعروض نون ونمشي | YES999','أدلة عملية عن كيفية التوفير في نون ونمشي بالسعودية والإمارات، مع أسعار محدّثة ونصائح للاستفادة من كود الخصم.',f'{bc}<div class="page" style="max-width:1100px"><h1>مدونة التوفير في نون ونمشي</h1>{items}</div>',[bs,il],sbar='none')
# static pages
def static(path,title,desc,inner,wrap='page',crumb=None,h1=None,sbar=None):
    inner=inner.replace('{{B}}',B)
    inner_tok=inner if '«verified»' in inner else None
    inner=inner.replace('«verified»',ard(VERIFIED) if VERIFIED else '')
    # One stamp per page: page() stamps it too, with the title that carries the " | YES999"
    # suffix, so stamping here as well hashed a different title and the two calls flipped the
    # date on every build (30-31 Dec 2026: eleven hub pages moved with nothing changed).
    bc,bs=crumbs([('/','الرئيسية'),(None,crumb or title)])
    h1=h1 or title
    if wrap=='post':
        pm=PG.get(path,{});d0=pm.get('date',UP);cov=B+pm.get('img','/assets/og.png')
        # datePublished is when the page was first published (pages_meta). dateModified is when
        # its content last changed, and that is the record - the same value that fills the
        # sitemap's lastmod and the footer. Here it was taken from pages_meta as well, a typed
        # date, so on 29 Dec 2026 these pages printed 1 December while their record and the
        # sitemap said 29.
        dmod=DATES.get(path,{}).get('d',d0)
        sch=[bs,{"@context":"https://schema.org","@type":"Article","headline":title,"description":desc,"datePublished":d0,"dateModified":dmod,"inLanguage":"ar","mainEntityOfPage":url(path),"image":[cov],"isPartOf":{"@id":WS_ID},"author":{"@id":ORG_ID},"publisher":{"@id":ORG_ID}}]
        fsa=faqschema(inner)
        if fsa:sch.append(fsa)
        page(path,title+' | YES999',desc,f'{bc}<article class="post"><h1>{title}</h1>{inner}</article>',sch,'article',img=cov,imgalt=pm.get('alt'),stampkey=inner_tok)
    elif wrap=='hub':
        fsa=faqschema(inner);sch=[bs]+([fsa] if fsa else [])
        ct=codetoday(iso=DATES.get(path,{}).get('d',UP)) if path in STORE_PATHS else ''
        page(path,title+('' if title.endswith('YES999') else ' | YES999'),desc,f'{bc}<div class="wrap store">{ct}<h1>{E(h1)}</h1>{inner}</div>',sch,sbar=sbar,stampkey=inner_tok)
    else:
        fsa=faqschema(inner);sch=[bs]+([fsa] if fsa else [])
        page(path,title+' | YES999',desc,f'{bc}<div class="page"><h1>{E(h1)}</h1>{inner}</div>',sch,sbar=sbar,stampkey=inner_tok)
for row in json.load(open('data/static.json',encoding='utf-8')):
    static(row[0],row[1],row[2],row[3],row[4] if len(row)>4 else 'page',row[5] if len(row)>5 else None,
           row[6] if len(row)>6 else None,row[7] if len(row)>7 else None)
    if row[0] not in urls:urls.append(row[0])
# home
HM=json.load(open('data/home_meta.json',encoding='utf-8'))
home=open('data/home.html',encoding='utf-8').read()
cards=pcgrid(HM['cards'])
hf=json.load(open('data/home_faq.json',encoding='utf-8'));fs=faqs([tuple(x) for x in hf])[1]
fh='<div class="faq">'+''.join(f'<details><summary>{E(q)}</summary><p>{E(a)}</p></details>' for q,a in hf)+'</div>'
ARLIST=''.join(f'<a href="{B}{r[0]}"><span class="t">{E(r[5] if len(r)>5 and r[5] else r[1])}</span><span class="c">صفحة</span></a>' for r in json.load(open('data/static.json',encoding='utf-8')) if r[0]!='/')
# The English blog is the hub for 78 English articles, and the root is where a reader and
# a crawler start. On 26 Dec 2026 an audit found 70 pages three clicks from the root
# because /en/ was linked but /en/blog/ was not, so every English article sat behind two
# hops from the only page that gets crawled. One link here puts all of them at two.
ARLIST='<a href="'+B+'/en/blog/"><span class="t">All English guides</span><span class="c">English blog</span></a>'+'<a href="'+B+'/blog/"><span class="t">كل المقالات والأدلة</span><span class="c">المدونة</span></a>'+ARLIST
home=home.replace('{{ARLIST}}',ARLIST)
home=home.replace('{{B}}',B).replace('{{CARDS}}',cards).replace('{{FAQ}}',fh).replace('{{ARD}}',ard(DATES.get('/',{}).get('d',UP))).replace('{{UP}}',UP).replace('{{N}}',str(len(arts))).replace('{{LOGO}}',LOGO).replace('{{CODETODAY}}',codetoday(iso=DATES.get('/',{}).get('d',UP)))
page('/',HM['title'],HM['desc'],home,[ORG,WS,fs],sbar='none')
# ---------- English pages ----------
def codecard_en(ds):
    U=UI['en']
    return f'<div class="codecard"><div class="cc-t"><span class="cc-k">{U["cc_k"]}</span><bdi class="code cc-code">YES999</bdi><span class="cc-h">{U["cc_h"]}</span></div><button class="btn lg" data-copy type="button">{U["copy"]}</button></div>'
def cta_en():
    U=UI['en']
    return f'<div class="cta-inline"><p>{U["cta_p"]}</p><button class="btn" data-copy type="button">{U["copy"]}</button></div>'
def static_en(r):
    p=EN_PREFIX+r['path'];wrap=r.get('wrap','page')
    inner=stamp_meta(r['body'].replace('{{B}}',B),DATES.get(p,{}).get('d',UP),'en')
    bc,bs=crumbs([('/','Home'),(None,r.get('crumb',r['title']))],lang='en')
    h1=r.get('h1',r['title']);fsa=faqschema(inner);sch=[bs]+([fsa] if fsa else [])
    if wrap=='hub':
        ct=codetoday('en',iso=DATES.get(EN_PREFIX+r['path'],{}).get('d',UP)) if r['path'] in STORE_PATHS else ''
        page(p,r['title'],r['desc'],f'{bc}<div class="wrap store">{ct}<h1>{E(h1)}</h1>{inner}</div>',sch,sbar=r.get('sbar'),lang='en',ar_path=r['path'])
    else:
        page(p,r['title'],r['desc'],f'{bc}<div class="page"><h1>{E(h1)}</h1>{inner}</div>',sch,sbar=r.get('sbar','none'),lang='en',ar_path=r['path'])
EN_URLS=[]
for r in EN_STATIC:
    static_en(r);EN_URLS.append(EN_PREFIX+r['path'])
for a in EN_ARTS:
    p=EN_PREFIX+f"/blog/{a['slug']}/";EN_URLS.append(p)
    _t=fill_tokens(a['title'],a['slug'],'en');_dsc=fill_tokens(a['desc'],a['slug'],'en')
    _d=stamp(p,_t,_dsc,a['b'],default=a.get('mod',a['date']))
    dc=ard_en(_d)
    imn=a.get('img',a['slug'])
    body,fl,toc=md(a['b'],a.get('store','both'),a['slug'],'en')
    fh=''
    if fl: fh,_=faqs(fl,lang='en')
    tc=f'<details class="toc"><summary>{UI["en"]["toc"]}</summary><ol>'+''.join(f'<li><a href="#s{i}">{E(t)}</a></li>' for i,t in toc)+'</ol></details>' if len(toc)>3 else ''
    sch=[{"@context":"https://schema.org","@type":"BlogPosting","headline":a['title'],"description":_dsc,"datePublished":a['date'],"dateModified":_d,"inLanguage":"en","mainEntityOfPage":url(p),"image":[B+f"/assets/posts/{imn}.jpg"],"isPartOf":{"@id":WS_ID},"author":{"@id":ORG_ID},"publisher":{"@id":ORG_ID}}]
    if fl:
        fs2=faqs(fl,lang='en')[1];sch.append(fs2)
    bc,bs=crumbs([('/','Home'),('/blog/','Guides'),(None,a.get('crumb',a['title']))],lang='en')
    rel=rels(EN_ARTS,a,lang='en')
    rl=''
    if rel:
        rl=f'<h2>{UI["en"]["rel"]}</h2><ul>'+''.join(f'<li><a href="{B}{EN_PREFIX}/blog/{x["slug"]}/">{E(x["title"])}</a></li>' for x in rel)+'</ul>'
    h=f'''{bc}<article class="post"><h1>{E(a.get('h1',a['title']))}</h1><p class="meta">Guides · {UI["en"]["meta"]} <bdi>{dc}</bdi></p>{hero(imn,a.get('alt',''))}{codecard_en(ard_en(VERIFIED))}{tc}{body}{cta_en()}{fh}{rl}
<p class="disc-line">{UI["en"]["disc"]}</p></article>'''
    page(p,_t,_dsc,h,sch,'article',img=B+f"/assets/posts/{imn}.jpg",imgalt=a.get('alt'),sbar=a.get('sbar'),lang='en',ar_path=f"/blog/{a['slug']}/",stampkey=a['b'],stampdate=_d)
if EN_ARTS:
    cards=''.join(f'<article class="pc"><a class="pc-i" href="{B}/en/blog/{a["slug"]}/"><img src="{B}/assets/posts/{a.get("img",a["slug"])}-600.webp" srcset="{B}/assets/posts/{a.get("img",a["slug"])}-600.webp 600w, {B}/assets/posts/{a.get("img",a["slug"])}.webp 1200w" sizes="(min-width:900px) 360px, 92vw" width="600" height="315" alt="{E(a.get("alt",""))}" loading="lazy" decoding="async"></a><div class="pc-b"><h3><a href="{B}/en/blog/{a["slug"]}/">{E(a["title"])}</a></h3><p>{E(a.get("blurb",a["desc"]))}</p></div></article>' for a in EN_ARTS)
    bc,bs=crumbs([('/','Home'),(None,'Guides')],lang='en')
    il={"@context":"https://schema.org","@type":"ItemList","itemListElement":[{"@type":"ListItem","position":i+1,"url":url(f"/en/blog/{a['slug']}/")} for i,a in enumerate(EN_ARTS)]}
    page(EN_PREFIX+'/blog/','Guides to codes, prices and returns | YES999','Practical English guides to using a discount code on Noon and Namshi: the basket steps, what to check before paying, and the store rules we can source.',f'{bc}<div class="page" style="max-width:1100px"><h1>Guides</h1><p>Every English guide on this site. Each one says what it knows, names its source and dates it.</p><div class="pcg">{cards}</div></div>',[bs,il],sbar='none',lang='en',ar_path='/blog/')
    EN_URLS.append(EN_PREFIX+'/blog/')
if os.path.exists('data/home_en.html'):
    HE=json.load(open('data/home_en_meta.json',encoding='utf-8'))
    hb=open('data/home_en.html',encoding='utf-8').read()
    hf=json.load(open('data/home_en_faq.json',encoding='utf-8'))
    fhh='<div class="faq">'+''.join(f'<details><summary>{E(q)}</summary><p>{E(x)}</p></details>' for q,x in hf)+'</div>'
    fsch=faqs(hf,lang='en')[1]
    ENLIST=('<a href="'+B+'/en/blog/"><span class="t">All English guides</span><span class="c">Guides</span></a>' if EN_ARTS else '')+''.join(f'<a href="{B}/en{r["path"]}"><span class="t">{E(r.get("crumb",r["title"]))}</span><span class="c">Guide</span></a>' for r in EN_STATIC)
    hb=hb.replace('{{ENLIST}}',ENLIST)
    hb=hb.replace('{{B}}',B).replace('{{FAQ}}',fhh).replace('{{ARD}}',ard_en(DATES.get('/en/',{}).get('d',UP))).replace('{{LOGO}}',LOGO).replace('{{N}}',str(len(arts))).replace('{{CODETODAY}}',codetoday('en',iso=DATES.get('/en/',{}).get('d',UP)))
    page(EN_PREFIX+'/',HE['title'],HE['desc'],hb,[ORG,WS,fsch],sbar='none',lang='en',ar_path='/')
    EN_URLS.append(EN_PREFIX+'/')
urls+=EN_URLS
open(OUT+'/sitemap.xml','w').write('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join(f'<url><loc>{url(u)}</loc><lastmod>{DATES.get(u,{}).get("d",UP)}</lastmod></url>' for u in urls)+'</urlset>')
open(OUT+'/robots.txt','w').write(f'User-agent: *\nAllow: /\nSitemap: {B}/sitemap.xml\nSitemap: {B}/sitemap-hubs.xml\n')
# A two-URL sitemap whose only job is to be a fresh, clean fetch for the two hub pages
# that link every article. Google has not read our main sitemap since 21 Dec, so this
# is a new entry point rather than an edit to a file whose status is stuck.
open(OUT+'/sitemap-hubs.xml','w').write('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
  +''.join(f'<url><loc>{url(u)}</loc><lastmod>{DATES.get(u,{}).get("d",UP)}</lastmod></url>' for u in ('/blog/','/en/blog/'))
  +'</urlset>')
json.dump(DATES,open(DATE_FILE,'w',encoding='utf-8'),ensure_ascii=False,indent=0,sort_keys=True)
open(OUT+'/404.html','w',encoding='utf-8').write('<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><title>الصفحة غير موجودة | YES999</title><meta name="robots" content="noindex"><body style="font-family:sans-serif;text-align:center;padding:60px"><h1>الصفحة غير موجودة</h1><p><a href="'+B+'/">العودة للرئيسية</a></p></body></html>')
# files that must survive a rebuild (search-console verification, etc.)
if os.path.isdir('static'):shutil.copytree('static',OUT,dirs_exist_ok=True)
print(len(arts),'articles',len(urls),'urls')


# A token that survives the build is a placeholder a reader can see: on 27 Dec 2026
# «readdate» reached the meta description, the og card and the JSON-LD of eight pages, so
# search results and social cards read the placeholder itself. The build now fails instead.
_leaks = []
for _dp, _dirs, _files in os.walk(OUT):
    for _f in _files:
        if not _f.endswith(('.html', '.xml')):
            continue
        _p = os.path.join(_dp, _f)
        _t = open(_p, encoding='utf-8').read()
        # Only the build's own token names: «» is also the site's normal Arabic quotation
        # mark, so a blanket match would flag half the corpus and teach everyone to ignore it.
        for _tok in ('«checked»', '«readdate»', '«readat»', '«band»', '«perpiece»', '«perml»'):
            if _tok in _t:
                _leaks.append((_p, _tok))
if _leaks:
    for _p, _tok in _leaks[:10]:
        print('FAIL: %s still carries the placeholder %s' % (_p, _tok))
    raise SystemExit('FAIL: %d built file(s) carry a placeholder; a reader would see it' % len(_leaks))

# The swap, not the build, is what publishes. Until 29 Dec 2026 the build deleted docs/ first
# and then wrote into it, so a crash half way left the repo with an empty site and the next
# push published the emptiness. Now the build writes docs.new, and docs/ is replaced only
# after every check above passed and the new tree has at least as many pages as the old one.
_new = sum(1 for _d, _s, _f in os.walk(OUT) for _x in _f if _x.endswith('.html'))
_old = sum(1 for _d, _s, _f in os.walk('docs') for _x in _f if _x.endswith('.html')) if os.path.isdir('docs') else 0
if _old and _new < _old:
    raise SystemExit('FAIL: the new tree has %d page(s) and the live one has %d; docs/ was left '
                     'untouched and %s kept for inspection' % (_new, _old, OUT))
shutil.rmtree('docs.old', ignore_errors=True)
if os.path.isdir('docs'):
    os.rename('docs', 'docs.old')
os.rename(OUT, 'docs')
shutil.rmtree('docs.old', ignore_errors=True)
print('published: %d page(s) in docs/ (the previous tree had %d)' % (_new, _old))
