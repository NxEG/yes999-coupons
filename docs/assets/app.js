(function(){
var d=document,root=d.documentElement,CODE='YES999';
var EN=root.lang==='en';
var S_={copied:['تم نسخ الكود','Copied'],longpress:['اضغط مطولاً لنسخ الكود: ','Long-press to copy: '],copyfail:['تعذر النسخ','Could not copy'],enterp:['اكتب سعر المنتج لنحسب لك الإجمالي','Enter the item price to see the total'],save:['توفير ','You save '],oforig:[' عن السعر الأصلي',' off the original price'],enterd:['اكتب نسبتي الخصم لترى الإجمالي','Enter both discounts to see the total'],openstore:['افتح ','Open ']};
function T(k){return S_[k][EN?1:0]}
var rm=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
/* theme */
function tc(v){var m=document.querySelector('meta[name=theme-color]');if(m)m.setAttribute('content',v==='dark'?'#121110':'#fffdf7')}
try{var t=localStorage.getItem('theme');if(t){root.setAttribute('data-theme',t);tc(t)}}catch(e){}
d.addEventListener('click',function(e){
 var tg=e.target.closest('[data-theme-toggle]');
 if(tg){var n=root.getAttribute('data-theme')==='light'?'dark':'light';root.setAttribute('data-theme',n);tc(n);try{localStorage.setItem('theme',n)}catch(x){}tg.setAttribute('aria-pressed',n==='light')}
 var b=e.target.closest('[data-copy]');
 if(b){copy(b)}
 var bg=e.target.closest('[data-burger]');
 if(bg){var nv=d.getElementById('nav');var o=nv.classList.toggle('open');bg.setAttribute('aria-expanded',o)}
});
function copy(b){
 var label=b.getAttribute('data-label')||b.textContent;if(!b.hasAttribute('data-label'))b.setAttribute('data-label',label);
 function done(ok){b.textContent=ok?T('copied'):T('longpress')+CODE;var l=d.getElementById('live');if(l)l.textContent=ok?T('copied'):T('copyfail');clearTimeout(b._t);b._t=setTimeout(function(){b.textContent=label},2200)}
 if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(CODE).then(function(){done(true)},function(){fb()})}else fb();
 function fb(){var x=d.createElement('textarea');x.value=CODE;x.setAttribute('readonly','');x.style.position='fixed';x.style.opacity='0';d.body.appendChild(x);x.select();var ok=false;try{ok=d.execCommand('copy')}catch(e){}d.body.removeChild(x);done(ok)}
}
/* checkout mock */
var co=null;
if(co){var ty=co.querySelector('.typed'),cr=co.querySelector('.caret');
 function final(){ty.textContent=CODE;co.setAttribute('data-s','3');if(cr)cr.style.display='none'}
 if(rm){final()}else{
  var run=function(){co.setAttribute('data-s','0');ty.textContent='';if(cr)cr.style.display='';var i=0;
   var tm=setInterval(function(){i++;ty.textContent=CODE.slice(0,i);if(i>=CODE.length){clearInterval(tm);setTimeout(function(){co.setAttribute('data-s','2');setTimeout(function(){co.setAttribute('data-s','3');if(cr)cr.style.display='none'},500)},500)}},180)};
  if('IntersectionObserver' in window){var io=new IntersectionObserver(function(en){if(en[0].isIntersecting){io.disconnect();setTimeout(run,600)}},{threshold:.4});io.observe(co)}else final()}
}
/* sticky bar after hero */
var sb=d.getElementById('sbar'),h=d.getElementById('hero')||d.querySelector('.codecard');
if(sb&&h){var ft=d.querySelector('footer'),up2=function(){var f=ft&&ft.getBoundingClientRect().top<innerHeight*.4;sb.classList.toggle('on',h.getBoundingClientRect().bottom<0&&!f)};addEventListener('scroll',up2,{passive:true});up2()}
/* store picker */
var pk=d.getElementById('pick');
if(pk){var st='noon',cn='sa';
 var L={noon:{sa:'https://www.noon.com/saudi-ar/',ae:'https://www.noon.com/uae-ar/'},namshi:{sa:'https://www.namshi.com/saudi-ar/',ae:'https://www.namshi.com/uae-ar/'}};
 var N={noon:'نون',namshi:'نمشي'},C={sa:'السعودية',ae:'الإمارات'};
 function up(){pk.querySelectorAll('[data-store]').forEach(function(b){b.setAttribute('aria-pressed',b.dataset.store===st)});
  pk.querySelectorAll('[data-country]').forEach(function(b){b.setAttribute('aria-pressed',b.dataset.country===cn)});
  pk.querySelectorAll('.panel').forEach(function(p){p.hidden=p.dataset.panel!==st});
  var g=d.getElementById('pick-go');g.href=L[st][cn];g.textContent=T('openstore')+N[st]+' '+C[cn];
  var gp=d.getElementById('pick-guide');gp.href=gp.dataset.base+st+'-'+cn+'/';}
 pk.addEventListener('click',function(e){var b=e.target.closest('button');if(!b)return;if(b.dataset.store){st=b.dataset.store;up()}if(b.dataset.country){cn=b.dataset.country;up()}});up()}
/* calculator */
var cp=d.getElementById('c-p');
if(cp){var cs=d.getElementById('c-s'),cx=d.getElementById('c-x'),bg2=d.getElementById('c-big'),sv=d.getElementById('c-save'),l0=d.getElementById('c-l0'),l1=d.getElementById('c-l1'),l2=d.getElementById('c-l2');
 function num(e){var v=parseFloat(e.value);return isFinite(v)&&v>0?v:0}
 function cl(v){return Math.min(100,v)}
 function f(v){return (Math.round(v*100)/100).toLocaleString('en-US')}
 var cur=null,raf=0;function tween(to){if(rm||cur===null){cur=to;bg2.textContent=f(to);return}cancelAnimationFrame(raf);var from=cur,t0=performance.now();(function st(n){var k=Math.min(1,(n-t0)/450),e=1-Math.pow(1-k,3);cur=from+(to-from)*e;bg2.textContent=f(cur);if(k<1)raf=requestAnimationFrame(st);else{cur=to;bg2.textContent=f(to)}})(t0)}
 [cs,cx].forEach(function(e){var sp=e.parentNode.querySelector('span');if(sp&&sp.textContent.indexOf('%')<0)sp.textContent+=' (%)'});
 function calc(){var p=num(cp),s=cl(num(cs)),x=cl(num(cx));var a=p*(1-s/100),t=a*(1-x/100);
  if(!p){l0.textContent=l1.textContent=l2.textContent=bg2.textContent='\u2014';cur=null}else{l0.textContent=f(p);l1.textContent=f(a);l2.textContent=f(t);tween(t)}var br=d.getElementById('c-bar');if(br)br.style.width=(p?Math.max(4,Math.round(t/p*100)):100)+'%';
  sv.textContent=!p?T('enterp'):(s||x)?T('save')+f(p-t)+T('oforig'):T('enterd')}
 [cp,cs,cx].forEach(function(e){e.addEventListener('input',calc)});calc()}
/* contact form */
var cf=d.getElementById('cf');
if(cf){var cfEN=d.documentElement.lang==='en',cfSend=cfEN?'Sending...':'جار الإرسال...',cfOK=cfEN?'Your message arrived. Thank you.':'وصلت رسالتك. شكرا لك.',cfBad=cfEN?'Could not send. Please try again later.':'تعذر الإرسال، حاول لاحقا.';cf.addEventListener('submit',function(e){e.preventDefault();var s=d.getElementById('cf-s'),bt=cf.querySelector('button');bt.disabled=true;s.textContent=cfSend;
 fetch(cf.action,{method:'POST',headers:{Accept:'application/json'},body:new FormData(cf)}).then(function(r){return r.json()}).then(function(j){if(j.success){s.textContent=cfOK;cf.reset()}else{s.textContent=cfBad}bt.disabled=false}).catch(function(){s.textContent=cfBad;bt.disabled=false})})}/* "the code today" date follows the visitor's clock, in Saudi time */
(function(){
 var els=d.querySelectorAll('[data-ct-date]');if(!els.length)return;
 var en=root.lang==='en';
 function fmt(dt){
  try{
   return new Intl.DateTimeFormat(en?'en-GB':'ar-EG-u-nu-latn',{timeZone:'Asia/Riyadh',day:'numeric',month:'long',year:'numeric'}).format(dt);
  }catch(e){
   try{return new Intl.DateTimeFormat(en?'en-GB':'ar-EG',{timeZone:'UTC',day:'numeric',month:'long',year:'numeric'}).format(dt)}catch(x){return null}
  }
 }
 var now=fmt(new Date());
 if(now){for(var i=0;i<els.length;i++)els[i].textContent=now}
})();

})();
