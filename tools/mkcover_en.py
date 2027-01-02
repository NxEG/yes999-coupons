import sys,re,subprocess,os
sys.path.insert(0,'/downloads/yes999_v11');sys.path.insert(0,'/downloads/yes999_v9');sys.path.insert(0,'/downloads/yes999_v6/img')
import render4

TITLES={
 'account-verification-otp':'The code is <em>the condition</em>',
 'noon-wishlist-how-to-use':'A list that <em>saves</em>',
 'noon-warranty-policy':'Who repairs, <em>and who pays</em>',
 'noon-installation-service':'<em>Installation</em>, not delivery',
 'noon-one-membership':'Is <em>noon One</em> worth it?',
 'namshi-bulk-orders-resale':'Bulk buying, <em>not here</em>',
 'noon-contactless-delivery':'Leave it at <em>the door</em>',
 'namshi-id-for-customs':'Why they want <em>your ID</em>',
 'namshi-exchange-process':'Exchange, <em>not return</em>',
 'noon-global-store-return':'Sending it <em>back</em>',
 'noon-gift-card-how-to-use':'A noon <em>gift card</em>',
 'noon-credits-expiry':'Credits that <em>end</em>',
 'why-discount-code-not-working':'Why the <em>code</em> fails',
 'check-order-total-before-paying':'Read the <em>total</em> before you pay',
 'how-to-spot-a-real-discount':'Is the <em>discount</em> real?',
 'noon-vs-namshi':'<em>Noon</em> or <em>Namshi?</em>',
 'noon-white-friday-guide':'A plan for <em>sale season</em>',
 'stack-store-discount-and-code':'Stack a discount and a <em>code?</em>',
 'noon-seller-types-explained':'Who <em>sells</em> your order?',
 'noon-order-tracking-statuses':'What your <em>status</em> means',
 'noon-refunds-where-money-goes':'Where your <em>refund</em> goes',
 'namshi-payment-methods':'How to <em>pay</em> on Namshi',
 'compare-products-before-buying':'Compare <em>two</em> products',
 'smart-shopping-checklist':'A <em>checklist</em> before you buy',
 'noon-electronics-buying-guide':'Check the <em>model</em> number',
 'namshi-shoes-buying-guide':'Shoes: <em>fit</em> comes first',
 'namshi-beauty-perfume-guide':'<em>Perfume</em> you cannot smell',
 'noon-grocery-saving-tips':'A basket that <em>wastes</em> less',
 'avoid-impulse-buying-online':'The <em>two-day</em> rule',
 'typing-vs-pasting-discount-code':'<em>Type</em> it or paste it?',
 'namshi-returns-exchange-tips':'Send it <em>back</em> right',
 'noon-cash-on-delivery':'<em>Cash</em> at the door',
 'namshi-cash-on-delivery-fees':'What cash <em>costs</em>',
 'noon-coupon-cashback-credits':'<em>Cashback</em> is not money',
 'non-returnable-items':'No way <em>back</em>',
 'exchange-or-refund':'<em>Swap</em> it or return it?',
 'pickup-points':'Five <em>days</em> to collect',
 'cancel-order-noon':'<em>Cancel</em> it in time',
 'free-delivery-threshold':'When shipping is <em>free</em>',
 'namshi-priority-delivery-fees':'<em>Same day</em>, what it costs',
 'namshi-cashback-how-it-works':'<em>Cashback</em>, two weeks later',
 'reading-product-reviews':'Read the <em>reviews</em> right',
 'namshi-global-shipping-fees':'<em>Global</em> items, extra fee',
 'noon-global-store-import-fees':'<em>Customs</em>, paid upfront',
 'namshi-gift-card-how-to-use':'Turn the card into <em>credit</em>',
 'noon-mobile-phones-buying-guide':'Keep the <em>seal</em> on',
 'buying-a-gift-without-size':'A gift in the <em>wrong</em> size',
 'warranty-and-after-sales':'<em>Warranty</em> or return?',
 'namshi-credit-after-return':'Where <em>credit</em> comes from',
 'noon-kids-toys-guide':'Toys that <em>cannot</em> come back',
 'namshi-bags-accessories-guide':'Keep the <em>box</em>',
 'yes999-saudi-vs-uae-checkout':'<em>Riyadh</em> or <em>Dubai?</em>',
 'unit-price-comparison':'Divide <em>before</em> you decide',
 'when-to-wait-or-buy':'<em>Wait</em>, or buy it now?',
 'namshi-cancel-order':'Stop it <em>before</em> shipping',
 'missing-item':'Where did the <em>item</em> go?',
 'multiple-shipments':'<em>One</em> order, many parcels',
 'update-delivery-address':'<em>Address</em> change, fast',
 'order-invoice':'Find the <em>invoice</em>',
 'noon-tamper-proof-seal':'<em>Sealed</em>, or it stays',
 'noon-phone-prices':'<em>Eight</em> phones, one read',
 'namshi-shoe-prices':'Shoes, <em>eight</em> prices',
 'noon-lego-prices':'<em>Eight</em> sets, one read',
 'namshi-perfume-prices':'<em>Eight</em> bottles, one read',
 'noon-small-appliance-prices':'<em>Eight</em> appliances, priced',
 'namshi-kids-clothing-prices':'Kids clothes, <em>priced</em>',
 'order-cancelled-by-store':'The store said <em>no</em>',
 'payment-declined-at-checkout':'Why the card said <em>no</em>',
 'namshi-first-order-coupon-terms':'First order, <em>first</em> coupon',
 'namshi-sizing-guide':'Measure once, <em>order right</em>',
 'namshi-customer-service':'Call, email, <em>callback</em>',
 'noon-customer-service':'Two steps to <em>support</em>',
 'how-to-use-yes999-noon':'Basket, code, <em>total</em>',
 'noon-new-customer-code':'New account, <em>new code</em>?',
 'keep-at-my-door':'Left at the <em>door</em>',
 'app-or-website':'App or <em>browser</em>?',
 'yes999-on-mobile-app-vs-browser':'Where the <em>field</em> hides',
 'noon-express-delivery':'Badge, then <em>option</em>',
 'delivery-estimate-before-ordering':'The date, before <em>paying</em>',
 'offer-terms-minimum-order-max-discount':'Minimum, ceiling, <em>exclusions</em>',
 'namshi-order-tracking':'Four <em>statuses</em>',
 'noon-collect-lockers':'Locker and a <em>PIN</em>',
 'noon-orders-delivery-returns-tips':'Before, at the door, <em>after</em>',
 'noon-payment-methods':'Card, wallet, <em>cash</em>',
 'noon-credits-withdrawal':'Credits to the <em>bank</em>',
 'namshi-sale-season-guide':'Arrive <em>prepared</em>',
 'noon-gift-shopping-guide':'Start from the <em>person</em>',
 'noon-home-appliances-guide':'Measure, then <em>choose</em>',
 'namshi-kids-clothing-guide':'Height, not <em>age</em> alone',
 'namshi-sportswear-guide':'Pick by <em>activity</em>',
 'namshi-modest-fashion-guide':'Fabric <em>first</em>',
 'noon-beauty-shopping-guide':'Authenticity <em>first</em>',
 'noon-furniture-home-decor-guide':'Measure, then <em>look</em>',
 'how-to-use-yes999-namshi':'Basket, code, <em>total</em>',
 'cancel-order-before-shipping':'Cancel, <em>before</em> it ships',
 'refuse-delivery-at-the-door':'<em>Refuse</em> it at the door',
}
BADGE='SHOPPING GUIDE'
STRIP='YES999 — the code for your Noon and Namshi basket in Saudi Arabia and the UAE'

ICONS={
 'account-verification-otp':('phone','qmark','check'),
 'noon-wishlist-how-to-use':('bag','star','check'),
 'noon-warranty-policy':('receipt','clipboard','check'),
 'noon-installation-service':('washer','truck','check'),
 'noon-one-membership':('bankcard','truck','hourglass'),
 'namshi-bulk-orders-resale':('layers','cart','qmark'),
 'noon-contactless-delivery':('truck','pin','check'),
 'namshi-id-for-customs':('clipboard','magnifier','check'),
 'namshi-exchange-process':('swap','truck','check'),
 'noon-global-store-return':('store','return','truck'),
 'noon-gift-card-how-to-use':('giftcard','tag','check'),
 'noon-credits-expiry':('giftcard','hourglass','qmark'),
 'noon-order-tracking-statuses':('truck','clipboard','qmark'),
 'noon-refunds-where-money-goes':('receipt','return','bankcard'),
 'namshi-payment-methods':('bankcard','cart','tag'),
 'compare-products-before-buying':('scale','tag','magnifier'),
 'smart-shopping-checklist':('clipboard','star','cart'),
 'noon-electronics-buying-guide':('laptop','tag','clipboard'),
 'namshi-shoes-buying-guide':('shoe','scale','return'),
 'namshi-beauty-perfume-guide':('perfume','lipstick','star'),
 'noon-grocery-saving-tips':('basket','receipt','cart'),
 'avoid-impulse-buying-online':('hourglass','cart','tag'),
 'typing-vs-pasting-discount-code':('clipboard','qmark','tag'),
 'namshi-returns-exchange-tips':('return','tag','truck'),
 'noon-cash-on-delivery':('receipt','truck','bankcard'),
 'namshi-cash-on-delivery-fees':('truck','receipt','tag'),
 'noon-coupon-cashback-credits':('giftcard','receipt','cart'),
 'non-returnable-items':('tag','qmark','cart'),
 'exchange-or-refund':('return','scale','tag'),
 'pickup-points':('pin','receipt','qmark'),
 'cancel-order-noon':('xticket','cart','bankcard'),
 'free-delivery-threshold':('truck','receipt','tag'),
 'namshi-priority-delivery-fees':('hourglass','truck','bankcard'),
 'namshi-cashback-how-it-works':('giftcard','truck','cart'),
 'reading-product-reviews':('magnifier','clipboard','qmark'),
 'namshi-global-shipping-fees':('truck','tag','receipt'),
 'noon-global-store-import-fees':('receipt','truck','bankcard'),
 'namshi-gift-card-how-to-use':('giftcard','cart','check'),
 'noon-mobile-phones-buying-guide':('phone','check','receipt'),
 'buying-a-gift-without-size':('gift','shirt','return'),
 'warranty-and-after-sales':('check','truck','qmark'),
 'namshi-credit-after-return':('giftcard','return','cart'),
 'noon-kids-toys-guide':('blocks','check','cart'),
 'namshi-bags-accessories-guide':('bag','tag','cart'),
 'yes999-saudi-vs-uae-checkout':('pin','bankcard','cart'),
 'unit-price-comparison':('scale','tag','cart'),
 'when-to-wait-or-buy':('hourglass','tag','cart'),
 'namshi-cancel-order':('xticket','truck','bankcard'),
 'missing-item':('qmark','receipt','truck'),
 'multiple-shipments':('layers','truck','receipt'),
 'update-delivery-address':('pin','truck','browser'),
 'order-invoice':('receipt','clipboard','bankcard'),
 'noon-tamper-proof-seal':('tape','check','qmark'),
 'noon-phone-prices':('phone','tag','cart'),
 'namshi-shoe-prices':('shoe','tag','cart'),
 'noon-lego-prices':('blocks','tag','cart'),
 'namshi-perfume-prices':('perfume','tag','cart'),
 'noon-small-appliance-prices':('washer','tag','cart'),
 'namshi-kids-clothing-prices':('kidstee','tag','cart'),
 'order-cancelled-by-store':('return','receipt','qmark'),
 'payment-declined-at-checkout':('bankcard','cart','qmark'),
 'namshi-first-order-coupon-terms':('tag','qmark','check'),
 'namshi-sizing-guide':('tape','shirt','scale'),
 'namshi-customer-service':('phone','browser','qmark'),
 'noon-customer-service':('phone','browser','qmark'),
 'how-to-use-yes999-noon':('cart','tag','check'),
 'noon-new-customer-code':('tag','qmark','cart'),
 'keep-at-my-door':('pin','receipt','qmark'),
 'app-or-website':('laptop','phone','qmark'),
 'yes999-on-mobile-app-vs-browser':('phone','laptop','tag'),
 'noon-express-delivery':('truck','tag','qmark'),
 'delivery-estimate-before-ordering':('calendar','cart','truck'),
 'offer-terms-minimum-order-max-discount':('tag','receipt','qmark'),
 'namshi-order-tracking':('truck','clipboard','check'),
 'noon-collect-lockers':('pin','receipt','qmark'),
 'noon-orders-delivery-returns-tips':('receipt','truck','check'),
 'noon-payment-methods':('bankcard','giftcard','truck'),
 'noon-credits-withdrawal':('giftcard','bankcard','check'),
 'namshi-sale-season-guide':('tag','calendar','shirt'),
 'noon-gift-shopping-guide':('gift','tag','check'),
 'noon-home-appliances-guide':('washer','tape','tag'),
 'namshi-kids-clothing-guide':('kidstee','tape','scale'),
 'namshi-sportswear-guide':('dumbbell','shirt','shoe'),
 'namshi-modest-fashion-guide':('dress','tape','tag'),
 'noon-beauty-shopping-guide':('lipstick','perfume','tag'),
 'noon-furniture-home-decor-guide':('sofa','tape','tag'),
 'how-to-use-yes999-namshi':('cart','tag','check'),
}
def ensure(slug):
    # an article with no cover entry in the Arabic data gets one, so the English
    # cover can be rendered from the same layout. Only the words are replaced below.
    import data
    if slug in data.D: return
    i=ICONS.get(slug,('cart','tag','qmark'))
    data.D[slug]=('عنوان','g',i[0],i[1],i[2],'alt','sub')
    data.LINES[slug]=data.LINES['check-order-total-before-paying']

def build(slug,out='/tmp/img22'):
    ensure(slug)
    h=render4.page(slug)
    # badge
    h=re.sub(r'(<div class="k"[^>]*>)[^<]*(</div>)', lambda m:m.group(1)+BADGE+m.group(2), h, count=1)
    # title
    h=re.sub(r'<h1>.*?</h1>', f'<h1 dir="ltr" style="text-align:right">{TITLES[slug]}</h1>', h, count=1, flags=re.S)
    # bottom strip
    h=re.sub(r'(<span class="tg" id="tg">)[^<]*(</span>)', lambda m:m.group(1)+STRIP+m.group(2), h, count=1)
    # shrink the title when the English line is long
    n=len(re.sub(r'<[^>]+>','',TITLES[slug]))
    if n>26:
        h=h.replace('<h1 dir="ltr"',f'<h1 style="font-size:{max(46,86-(n-26)*2)}px" dir="ltr"',1)
    # keep the English title on one line: no wrapping, then shrink to fit
    h=h.replace('</body>','<script>var t=document.querySelector("h1");t.style.whiteSpace="nowrap";var fs=parseFloat(getComputedStyle(t).fontSize);while(t.scrollWidth>t.clientWidth+1&&fs>34){fs-=2;t.style.fontSize=fs+"px"}</script></body>')
    os.makedirs(out,exist_ok=True)
    hp=f'{out}/{slug}-en.html';pp=f'{out}/{slug}-en.png'
    open(hp,'w',encoding='utf-8').write(h)
    subprocess.run(['google-chrome','--headless','--no-sandbox','--disable-gpu','--hide-scrollbars',
        '--force-device-scale-factor=1','--window-size=1200,630','--virtual-time-budget=4000',
        '--allow-file-access-from-files','--screenshot='+pp,'file://'+hp],capture_output=True,timeout=90)
    return pp

# English covers for the English articles. The Arabic covers are generated by the
# render4 pipeline in /downloads/yes999_v11 and must not be regenerated from here:
# this script only rewrites the words on an existing Arabic cover (headline, badge,
# bottom strip) and renders an English variant to <slug>-en.png.
# usage: python3 tools/mkcover_en.py <arabic-slug>   (add the slug to TITLES first)
if __name__=='__main__':
    print(build(sys.argv[1]))
