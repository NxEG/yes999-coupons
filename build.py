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
try: DATES=json.load(open(DATE_FILE,encoding='utf-8'))
except Exception: DATES={}
import datetime,hashlib
TODAY=datetime.date.today().isoformat()
def stamp(path,title,desc,body):
    """Remember the date a page's own content last changed, so sitemap lastmod
    only moves when the page really changes (the global footer date is excluded)."""
    h=hashlib.sha256((title+'\n'+desc+'\n'+body).encode('utf-8')).hexdigest()
    rec=DATES.get(path)
    if not rec:
        DATES[path]={'h':h,'d':TODAY}
    elif not rec.get('h'):
        rec['h']=h
    elif rec['h']!=h:
        rec['h']=h; rec['d']=TODAY
    return DATES[path]['d']
def jl(o):return '<script type="application/ld+json">'+json.dumps(o,ensure_ascii=False)+'</script>'
LOGO='<svg viewBox="0 0 32 32" fill="none" stroke="var(--pr)" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><rect x="6" y="6" width="20" height="20" rx="2"/><rect x="6" y="6" width="20" height="20" rx="2" transform="rotate(45 16 16)"/><path d="M12 16.5l3 3 5.5-6"/></svg>'
def page(path,title,desc,body,schema=(),og='website',extra_head=''):
    canon=url(path)
    sch=''.join(jl(x) for x in schema)
    nav=''.join(f'<a href="{B}{h}">{t}</a>' for h,t in NAV)
    h=f'''<!doctype html><html lang="ar" dir="rtl" data-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{canon}">
<link rel="alternate" hreflang="ar" href="{canon}"><link rel="alternate" hreflang="x-default" href="{canon}">
<meta name="robots" content="index,follow,max-image-preview:large"><meta name="theme-color" content="#06130f">
<meta property="og:type" content="{og}"><meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{canon}"><meta property="og:locale" content="ar_AR"><meta property="og:site_name" content="YES999">
<meta property="og:image" content="{B}/assets/og.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{B}/assets/og.png"><link rel="icon" href="{B}/assets/favicon.svg" type="image/svg+xml">
<script>try{{var t=localStorage.getItem('theme');if(t)document.documentElement.setAttribute('data-theme',t)}}catch(e){{}}</script>
<link rel="preload" href="{B}/assets/fonts/cairo-700-900-ar.woff2" as="font" type="font/woff2" crossorigin><link rel="preload" href="{B}/assets/fonts/ibmplexsansarabic-400-ar.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{B}/assets/fonts.css"><link rel="stylesheet" href="{B}/assets/style.css">{extra_head}{sch}</head><body>
<a class="skip" href="#main">انتقل إلى المحتوى</a>
<header class="hd"><div class="w"><a class="logo" href="{B}/" aria-label="YES999 الرئيسية">{LOGO}<span>YES<b>999</b></span></a>
<nav class="nav" id="nav" aria-label="القائمة الرئيسية">{nav}</nav>
<div style="display:flex;gap:8px"><button class="ibtn" data-theme-toggle aria-label="تبديل الوضع الفاتح والداكن" type="button"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg></button><button class="ibtn burger" data-burger aria-expanded="false" aria-controls="nav" aria-label="القائمة" type="button"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg></button></div></div></header>
<main id="main">{body}</main>
<div class="sbar" id="sbar"><span><bdi class="code">YES999</bdi></span><button class="btn" data-copy type="button">انسخ الكود</button></div>
<footer class="ft"><div class="w"><div class="ftg"><div class="ftb"><a class="logo" href="{B}/" aria-label="YES999">{LOGO}<span>YES<b>999</b></span></a><p>دليل مستقل لاستخدام كود الخصم YES999 في نون ونمشي بالسعودية والإمارات. غير تابع لنون أو نمشي.</p></div>
<nav aria-label="المتاجر"><h2>المتاجر</h2><a href="{B}/noon-sa/">نون السعودية</a><a href="{B}/noon-ae/">نون الإمارات</a><a href="{B}/namshi-sa/">نمشي السعودية</a><a href="{B}/namshi-ae/">نمشي الإمارات</a></nav>
<nav aria-label="الأدلة"><h2>الأدلة</h2><a href="{B}/how-to-use/">طريقة الاستخدام</a><a href="{B}/blog/">المدونة</a><a href="{B}/faq/">الأسئلة الشائعة</a><a href="{B}/methodology/">منهجيتنا</a></nav>
<nav aria-label="عن الموقع"><h2>عن الموقع</h2><a href="{B}/about/">من نحن</a><a href="{B}/disclosure/">الإفصاح</a><a href="{B}/privacy/">الخصوصية</a><a href="{B}/contact/">اتصل بنا</a></nav></div>
<p class="ftn">قد نحصل على عمولة عند الشراء عبر الروابط دون تكلفة إضافية عليك. آخر تحديث: {UP}</p></div></footer>
<div id="live" class="sr" aria-live="polite"></div>
<script src="{B}/assets/app.js" defer></script></body></html>'''
    d=os.path.join('docs',path.strip('/'));os.makedirs(d,exist_ok=True)
    h=h.replace('__WEB3FORMS_KEY__',S.get('web3forms_key','__WEB3FORMS_KEY__'))
    open(os.path.join(d,'index.html'),'w',encoding='utf-8').write(h)
    stamp(path,title,desc,body)
def crumbs(items):
    h='<nav class="crumbs w" aria-label="breadcrumb">'+' › '.join(f'<a href="{B}{p}">{E(t)}</a>' if p else E(t) for p,t in items)+'</nav>'
    s={"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":i+1,"name":t,"item":url(p) if p else None} for i,(p,t) in enumerate(items)]}
    for e in s['itemListElement']:
        if e['item'] is None:del e['item']
    return h,s
def faqs(fs):
    h='<h2>أسئلة شائعة</h2>'+''.join(f'<details><summary>{E(q)}</summary><p>{E(a)}</p></details>' for q,a in fs)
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
def md(txt,st):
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
    return s,fl,toc
def inline(t):
    t=E(t)
    t=re.sub(r'\*\*(.+?)\*\*',r'<strong>\1</strong>',t)
    t=re.sub(r'\[(.+?)\]\((.+?)\)',lambda m:f'<a href="{(m.group(2) if m.group(2).startswith("http") else B+m.group(2))}"'+(' rel="sponsored nofollow noopener" target="_blank"' if m.group(2).startswith('http') else '')+f'>{m.group(1)}</a>',t)
    return t
def parse(f):
    raw=open(f,encoding='utf-8').read();hd,body=raw.split('\n---\n',1);m={}
    for l in hd.strip().split('\n'):
        k,v=l.split(':',1);m[k.strip()]=v.strip()
    return m,body
if os.path.exists('docs'):shutil.rmtree('docs')
shutil.copytree('assets','docs/assets');open('docs/.nojekyll','w').write('')
arts=[]
for f in sorted(glob.glob('content/articles/*.md')):
    m,b=parse(f);m['slug']=os.path.basename(f)[:-3];m['b']=b;arts.append(m)
arts.sort(key=lambda a:a['date'],reverse=True)
urls=['/','/blog/','/how-to-use/','/faq/','/methodology/','/about/','/disclosure/','/privacy/','/contact/']+[f'/{h}/' for h in HUBS]
for a in arts:
    p=f"/blog/{a['slug']}/";urls.append(p);st=a.get('store','both')
    cr=[('/','الرئيسية'),('/blog/','المدونة'),(None,a['title'])] if a.get('raw')!='1' else [('/','الرئيسية'),(None,a.get('crumb',a['title']))]
    bc,bs=crumbs(cr)
    sch=[bs,{"@context":"https://schema.org","@type":"BlogPosting","headline":a['title'],"description":a['desc'],"datePublished":a['date'],"dateModified":a.get('mod',a['date']),"inLanguage":"ar","mainEntityOfPage":url(p),"image":[B+"/assets/og.png"],"isPartOf":{"@id":WS_ID},"author":{"@id":ORG_ID},"publisher":{"@id":ORG_ID}}]
    if a.get('raw')=='1':
        h=f'''{bc}<article class="post"><h1>{E(a.get('h1',a['title']))}</h1>{a['b'].strip().replace('{{B}}',B)}</article>'''
        page(p,a['title']+' | YES999',a['desc'],h,sch,'article');continue
    body,fl,toc=md(a['b'],st)
    fh=''
    if fl:
        fh,fs=faqs(fl);sch.append(fs)
    tc='<div class="toc"><strong>محتوى المقال</strong><ol>'+''.join(f'<li><a href="#s{i}">{E(t)}</a></li>' for i,t in toc)+'</ol></div>' if len(toc)>3 else ''
    rel=[x for x in arts if x['cluster']==a['cluster'] and x['slug']!=a['slug']][:3]
    rl='<h2>مقالات ذات صلة</h2><ul>'+''.join(f"<li><a href=\"{B}/blog/{x['slug']}/\">{E(x['title'])}</a></li>" for x in rel)+'</ul>' if rel else ''
    h=f'''{bc}<article class="post"><h1>{E(a.get('h1',a['title']))}</h1><p class="meta">{CL[a['cluster']]} · آخر تحديث {a.get('mod',a['date'])}</p>{tc}{body}{cta(st)}{fh}{rl}
<p class="disc-line">إفصاح: قد نحصل على عمولة عند الشراء عبر روابطنا دون تكلفة إضافية عليك. الأسعار والعروض تتغير باستمرار، تحقق دائماً من السعر النهائي في صفحة المتجر قبل الدفع.</p></article>'''
    page(p,a['title']+' | YES999',a['desc'],h,sch,'article')
urls+=['/best-discount-code/','/working-discount-code/','/coupon/','/noon/','/namshi/','/saudi-arabia-coupons/','/uae-coupons/']
if '/blog/noon-new-customer-code/' in urls:
    urls.remove('/blog/noon-new-customer-code/');urls.append('/blog/noon-new-customer-code/')
# blog index
items=''.join(f"<div class='card'><h2><a href=\"{B}/blog/{a['slug']}/\">{E(a['title'])}</a></h2><p class='meta'>{CL[a['cluster']]}</p><p>{E(a['desc'])}</p></div>" for a in arts)
bc,bs=crumbs([('/','الرئيسية'),(None,'المدونة')])
il={"@context":"https://schema.org","@type":"ItemList","itemListElement":[{"@type":"ListItem","position":i+1,"url":url(f"/blog/{a['slug']}/")} for i,a in enumerate(arts)]}
page('/blog/','مدونة كود الخصم: أدلة وأسعار وعروض نون ونمشي | YES999','أدلة عملية عن كيفية التوفير في نون ونمشي بالسعودية والإمارات، مع أسعار محدّثة ونصائح للاستفادة من كود الخصم.',f'{bc}<div class="page" style="max-width:1100px"><h1>مدونة التوفير في نون ونمشي</h1><div class="grid">{items}</div></div>',[bs,il])
# hubs
for k,(t,store,cn,link,sn) in HUBS.items():
    p=f'/{k}/';bc,bs=crumbs([('/','الرئيسية'),(None,t)])
    rel=[a for a in arts if a.get('store') in(store,'both')][:6]
    rl=''.join(f"<li><a href=\"{B}/blog/{a['slug']}/\">{E(a['title'])}</a></li>" for a in rel)
    fq=[(f'كيف أستخدم كود YES999 في {sn}؟','افتح سلة الشراء، ثم أدخل الكود في خانة كود الخصم أو القسيمة قبل الدفع، وتأكد من ظهور الخصم في الإجمالي النهائي.'),
        ('هل الكود يعمل على كل المنتجات؟','تختلف شروط كل كود حسب المتجر والفئة والعرض. راجع شروط الكود في السلة وتحقق من السعر النهائي قبل إتمام الطلب.'),
        ('هل يمكن جمعه مع خصم المتجر؟','يعتمد ذلك على شروط العرض وقت الشراء. تعرض لك السلة النتيجة: إن قُبل الكود مع خصم الموقع فسينخفض الإجمالي، وإن لم يُقبل فتقرأ سبب الرفض.')]
    fh,fs=faqs(fq)
    h=f'''{bc}<div class="wrap"><h1>{t}: كيف تستخدمه في {cn}</h1><p>صفحة مخصصة لمن يبحث عن <strong>{t}</strong> وطريقة تطبيقه خطوة بخطوة على طلبات {sn}.</p>
{cta(store)}<p>{store_links(store)}</p>
<h2>طريقة التطبيق</h2><ol class="steps"><li>أضف المنتج إلى السلة من {sn}.</li><li>انتقل إلى السلة وابحث عن خانة كود الخصم أو القسيمة.</li><li>الصق YES999 واضغط تطبيق.</li><li>راجع الإجمالي النهائي قبل التأكيد.</li></ol>
<h2>مقالات مفيدة</h2><ul>{rl}</ul>{fh}</div>'''
    page(p,f'{t} | كود خصم YES999',f'{t}: طريقة استخدام الكود YES999 في {sn} خطوة بخطوة، مع نصائح لتتأكد من الخصم قبل الدفع.',h,[bs,fs])
# static pages
def static(path,title,desc,inner,wrap='page',crumb=None):
    inner=inner.replace('{{B}}',B)
    bc,bs=crumbs([('/','الرئيسية'),(None,crumb or title)])
    if wrap=='post':
        page(path,title+' | YES999',desc,f'{bc}<article class="post"><h1>{title}</h1>{inner}</article>',[bs])
    else:
        page(path,title+' | YES999',desc,f'{bc}<div class="page"><h1>{title}</h1>{inner}</div>',[bs])
for row in json.load(open('data/static.json',encoding='utf-8')):
    static(row[0],row[1],row[2],row[3],row[4] if len(row)>4 else 'page',row[5] if len(row)>5 else None)
# home
home=open('data/home.html',encoding='utf-8').read()
cards=''.join(f"<a href=\"{B}/blog/{a['slug']}/\"><span class=\"n\">{i+1:02d}</span><span class=\"t\">{E(a['title'])}</span><span class=\"c\">{CL[a['cluster']]}</span></a>" for i,a in enumerate(arts[:7]))
hf=json.load(open('data/home_faq.json',encoding='utf-8'));fs=faqs([tuple(x) for x in hf])[1]
fh='<div class="faq">'+''.join(f'<details><summary>{E(q)}</summary><p>{E(a)}</p></details>' for q,a in hf)+'</div>'
home=open('data/home.html',encoding='utf-8').read()
home=home.replace('{{B}}',B).replace('{{CARDS}}',cards).replace('{{FAQ}}',fh).replace('{{UP}}',UP).replace('{{N}}',str(len(arts))).replace('{{LOGO}}',LOGO)
page('/','كود خصم YES999 لنون ونمشي | السعودية والإمارات','كود خصم لنون ونمشي في السعودية والإمارات: كود YES999 مع شرح الاستخدام، حاسبة التوفير وأدلة وأسعار محدّثة. تحقق من الخصم قبل الدفع.',home,[ORG,WS,fs])
open('docs/sitemap.xml','w').write('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join(f'<url><loc>{url(u)}</loc><lastmod>{DATES.get(u,{}).get("d",UP)}</lastmod></url>' for u in urls)+'</urlset>')
open('docs/robots.txt','w').write(f'User-agent: *\nAllow: /\nSitemap: {B}/sitemap.xml\n')
json.dump(DATES,open(DATE_FILE,'w',encoding='utf-8'),ensure_ascii=False,indent=0,sort_keys=True)
open('docs/404.html','w',encoding='utf-8').write('<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><title>الصفحة غير موجودة | YES999</title><meta name="robots" content="noindex"><body style="font-family:sans-serif;text-align:center;padding:60px"><h1>الصفحة غير موجودة</h1><p><a href="'+B+'/">العودة للرئيسية</a></p></body></html>')
# files that must survive a rebuild (search-console verification, etc.)
if os.path.isdir('static'):shutil.copytree('static','docs',dirs_exist_ok=True)
print(len(arts),'articles',len(urls),'urls')
