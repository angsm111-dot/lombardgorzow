"""Publish the homepage, contact map and four-metal pricing on lombardgorzow.com."""
import os
from pathlib import Path
import re
import runpy

TARGETS = ('index.html', 'kontakt/index.html', 'cennik-zlota/index.html', 'prices-four-metals.js')
shared = runpy.run_path('deploy-blog-overlay.py')
PUBLIC, PRIVATE = shared['PUBLIC'], shared['PRIVATE']
read, write, absent = (shared[name] for name in ('read', 'write', 'absent'))
replace_one = shared['replace_one']

HOME_STYLE = """
<style id="sezam-hero-readable">
.page-home-calculator .welcome-offer{max-width:623px;min-height:188px;padding:24px 30px;gap:clamp(16px,2vw,31px);box-sizing:border-box}
.page-home-calculator .welcome-rate>strong{font-size:clamp(72px,7vw,86px)}
.page-home-calculator .welcome-rate>strong>span{font-size:.56em}
.page-home-calculator .welcome-rate>span{font-size:18px}
.page-home-calculator .welcome-copy>strong{font-size:clamp(23px,2.4vw,32px)}
.page-home-calculator .welcome-copy>span,.page-home-calculator .welcome-copy>a{font-size:15px}
.page-home-calculator .hero-actions{display:flex;flex-wrap:wrap;gap:12px}
.page-home-calculator .hero-actions .btn{font-size:16px;line-height:1.3;white-space:normal}
.page-home-calculator .hero-trust>span:last-child{font-size:clamp(17px,2vw,21px);line-height:1.45;color:#494131}
.page-home-calculator .hero-trust strong{font-size:inherit}
@media(max-width:480px){
  .page-home-calculator .welcome-offer{min-height:178px;padding:20px 14px;gap:14px}
  .page-home-calculator .welcome-rate{padding-right:12px}
  .page-home-calculator .hero-actions .btn{flex:1 1 140px;padding-inline:12px;text-align:center;justify-content:center}
}
</style>
"""
CONTACT_MAP = """
<section id="mapa-dojazdu" style="margin-top:24px" aria-labelledby="mapa-dojazdu-tytul">
  <h2 id="mapa-dojazdu-tytul" style="font-size:clamp(24px,4vw,36px);margin-bottom:12px">Mapa dojazdu do Lombardu SEZAM</h2>
  <iframe title="Mapa Google — Lombard SEZAM, Pocztowa 11, Gorzów Wielkopolski"
    src="https://maps.google.com/maps?q=Lombard%20SEZAM%2C%20Pocztowa%2011%2C%20Gorz%C3%B3w%20Wielkopolski&amp;output=embed"
    width="1000" height="420" style="display:block;width:100%;height:clamp(300px,48vw,420px);border:1px solid #d6cec1"
    loading="lazy" referrerpolicy="no-referrer-when-downgrade" allowfullscreen></iframe>
</section>
"""

import re
import xml.etree.ElementTree as ET

NAV = '<style id="sezam-metal-menu">@media(min-width:1121px){#main-nav>a{font-size:calc(1em + 2px)}}</style>'
HERO = """<style id="sezam-hero-actions-finish">
.page-home-calculator .welcome-copy>a.welcome-button,
.page-home-calculator .hero-actions>a.hero-loan-button{
 background:linear-gradient(112deg,#f1e4ca,#fffaf0 46%,#eee0c4);
 color:#49361d;border:1px solid #cbb491;box-shadow:inset 0 1px #fff
}
.page-home-calculator .welcome-copy>a.welcome-button{
 display:inline-flex;align-items:center;min-height:43px;padding:8px 14px;border-radius:9px;font-weight:600;text-align:center
}
.page-home-calculator .hero-actions>a.hero-gold-button{
 background:linear-gradient(112deg,#c8a05b,#f3e0af 48%,#cda765);
 color:#403018;border:1px solid #ae884b;box-shadow:inset 0 1px #fff8
}
.page-home-calculator .welcome-copy>a.welcome-button:hover,
.page-home-calculator .hero-actions>a:is(.hero-loan-button,.hero-gold-button):hover{filter:brightness(.96)}
</style>"""
METALS = """<style id="sezam-cool-metals">
.gold-pricing{--cool-metal:linear-gradient(115deg,#d3d9dc,#fafcfd 46%,#dce2e5)}
.gold-pricing[data-metal="platinum"]{--cool-metal:linear-gradient(115deg,#cbd3da,#f7f9fc 46%,#d8e0e6)}
.gold-pricing[data-metal="palladium"]{--cool-metal:linear-gradient(115deg,#bfcbce,#f3f7f8 46%,#d0dbde)}
.gold-pricing .price-metal-tabs button:not([data-price-metal="gold"]),
.gold-pricing:not([data-metal="gold"]) .price-tabs button{
 background:var(--cool-metal);color:#44535c;border-color:#a9b5bc;box-shadow:inset 0 1px #fff
}
.gold-pricing .price-metal-tabs button:not([data-price-metal="gold"])[aria-pressed="true"],
.gold-pricing:not([data-metal="gold"]) .price-tabs button[aria-selected="true"]{
 background:var(--cool-metal);color:#293a43;border-color:#728891;box-shadow:inset 0 1px #fff,inset 0 -3px #899ca5
}
body .gold-pricing:not([data-metal="gold"]) .price-actions .price-call{
 background:var(--cool-metal);color:#293a43;border-color:#84949d
}
.gold-pricing :is(.price-metal-tabs,.price-tabs) button:not([data-price-metal="gold"]):focus-visible{
 outline:2px solid #627b89;outline-offset:3px
}
</style>"""

def refine_page(name, page):
    if 'id="main-nav"' not in page:
        return page
    page = re.sub(r'(<a\b[^>]*\bhref="/cennik-zlota/"[^>]*>)Cennik złota(?=</a>)',
                  r'\g<1>Cennik skupu metali', page)
    if 'id="sezam-metal-menu"' not in page:
        page = replace_one('</head>', NAV + '</head>', page)
    if name == 'index.html' and 'id="sezam-hero-actions-finish"' not in page:
        page = replace_one(r'<strong>Dobry początek w SEZAMIE\.</strong><a href="/kalkulator/">',
                           '<strong>Najniższe opłaty w Gorzowie</strong><a class="welcome-button" href="/kalkulator/">', page)
        page = replace_one(r'<span>za 30 dni</span></div>\s*<div class="welcome-copy">',
                           '<span>na 30 dni</span></div>\n  <div class="welcome-copy">', page)
        page = replace_one(r'<a class="btn btn-blue" href="/kalkulator/">Sprawdź koszt pożyczki',
                           '<a class="btn hero-loan-button" href="/kalkulator/">Sprawdź koszt pożyczki', page)
        page = replace_one(r'<a class="btn btn-white" href="/cennik-zlota/">Zobacz cennik skupu złota',
                           '<a class="btn hero-gold-button" href="/cennik-zlota/">Zobacz cennik skupu złota', page)
        page = replace_one('</head>', HERO + '</head>', page)
    if name == 'cennik-zlota/index.html' and 'id="sezam-cool-metals"' not in page:
        page = replace_one('</head>', METALS + '</head>', page)
    return page

def nav_targets(sitemap):
    for loc in ET.fromstring(sitemap).findall('.//{*}loc'):
        match = re.fullmatch(r'https://lombardgorzow\.com/((?:[a-z0-9-]+/){1,2})', loc.text or '')
        if match and not match[1].startswith('na-sprzedaz/'):
            yield match[1] + 'index.html'


def prepare(originals):
    home, contact, prices = (originals[name].decode('utf-8') for name in TARGETS[:3])
    if 'id="sezam-hero-readable"' not in home:
        home = replace_one(r'<div class="hero-actions">.*?</div>', '''
<div class="hero-actions">
  <a class="btn btn-blue" href="/kalkulator/">Sprawdź koszt pożyczki</a>
  <a class="btn btn-white" href="/cennik-zlota/">Zobacz cennik skupu złota</a>
</div>''', home, re.S)
        home = replace_one(r'<span>Od ponad 25 lat po sąsiedzku\.<br><strong>Rzeczowo\. Dyskretnie\. Po ludzku\.</strong></span>',
                           '<span><strong>Od ponad 25 lat na rynku.</strong><br>Rzeczowo. Dyskretnie. Po ludzku.</span>', home)
        home = replace_one('</head>', HOME_STYLE + '</head>', home)
    if 'id="mapa-dojazdu"' not in contact:
        contact = replace_one(r'(?:</div>){3}</section>(?=\s*<a class="reviews-strip)', '</div></div>' + CONTACT_MAP + '</div></section>', contact)
    if 'data-price-metal="platinum"' not in prices:
        marker = '    </div>\n    <p class="price-step"><span>02</span>'
        buttons = []
        for metal, symbol, label in [('platinum', 'Pt', 'Platyna'), ('palladium', 'Pd', 'Pallad')]:
            buttons.append(f'      <button type="button" data-price-metal="{metal}" aria-pressed="false">'
                           f'<span class="price-metal-symbol" aria-hidden="true">{symbol}</span>'
                           f'<span><strong>{label}</strong><small>Sprawdź ceny skupu</small></span>'
                           '<span class="price-metal-check" aria-hidden="true">✓</span></button>')
        prices = replace_one(re.escape(marker), '\n'.join(buttons) + '\n' + marker, prices)
        prices = replace_one(r'src="/prices\.js[^"]*"', 'src="/prices-four-metals.js?v=1"', prices)
        prices = replace_one(r'Sprawdź, ile warte jest<br><span class="soft">Twoje złoto\.</span>',
                             'Sprawdź ceny skupu<br><span class="soft">metali szlachetnych.</span>', prices)
        prices = replace_one('</head>', '''<style>
.gold-pricing .price-metal-tabs{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}
@media(min-width:1000px){.gold-pricing .price-metal-tabs{grid-template-columns:repeat(4,minmax(0,1fr))}}
@media(max-width:480px){.gold-pricing .price-metal-tabs button{min-width:0;padding:10px 6px;gap:5px}}
</style></head>''', prices)
    js = Path('deploy/prices-four-metals.js').read_bytes()
    pages = dict(zip(TARGETS, [home.encode(), contact.encode(), prices.encode(), js]))
    pages.update({name: data for name, data in originals.items() if name not in pages and data is not None})
    return {name: refine_page(name, data.decode()).encode() if name.endswith('.html') else data
            for name, data in pages.items()}

def publish():
    import paramiko

    run = os.environ['GITHUB_RUN_ID'] + '-' + os.environ['GITHUB_RUN_ATTEMPT']
    if not re.fullmatch(r'\d+-\d+', run):
        raise ValueError('Invalid run identifier')
    stage = PRIVATE + '/menu-hero-metals-' + run
    client = paramiko.SSHClient()
    client.load_host_keys('deploy/jdm_known_hosts_web13')
    client.set_missing_host_key_policy(paramiko.RejectPolicy())
    client.connect('web13.jdm.pl', port=2233, username='vvictgzv', password=os.environ['JDM_PASSWORD'],
                   look_for_keys=False, allow_agent=False, timeout=20)
    try:
        lock, output, _ = client.exec_command(
            "flock -w 30 /home/vvictgzv/.sezam-nowa-deploy/deployment.lock sh -c 'echo LOCKED; cat >/dev/null'", timeout=35)
        if output.readline().strip() != 'LOCKED':
            raise RuntimeError('Deployment lock unavailable')
        with client.open_sftp() as sftp:
            originals = {name: None if absent(sftp, PUBLIC + '/' + name) else read(sftp, PUBLIC + '/' + name)
                         for name in TARGETS}
            sitemap = read(sftp, PUBLIC + '/sitemap.xml')
            extra = dict.fromkeys(['assets/sales-template.html', *nav_targets(sitemap)])
            for name in extra.keys() - originals.keys():
                if not absent(sftp, PUBLIC + '/' + name):
                    originals[name] = read(sftp, PUBLIC + '/' + name)
            prepared = prepare(originals)
            sftp.mkdir(stage, 0o700)
            paths = {}
            published = []
            try:
                # The pricing page references the new asset, so publish the asset first.
                for i, name in enumerate(reversed(prepared)):
                    if prepared[name] == originals[name]:
                        continue
                    backup = f'{stage}/before-{i}'
                    pending = f'{stage}/after-{i}'
                    paths[name] = backup
                    if originals[name] is not None:
                        write(sftp, backup, originals[name], 0o600)
                    write(sftp, pending, prepared[name], 0o644)
                    sftp.posix_rename(pending, PUBLIC + '/' + name)
                    published.append(name)
                for name, data in prepared.items():
                    if read(sftp, PUBLIC + '/' + name) != data:
                        raise ValueError(f'Production check differed for {name}')
            except Exception:
                for name in reversed(published):
                    if originals[name] is None:
                        sftp.remove(PUBLIC + '/' + name)
                    else:
                        sftp.chmod(paths[name], 0o644)
                        sftp.posix_rename(paths[name], PUBLIC + '/' + name)
                raise
            print('Verified production files: ' + ', '.join(prepared))
        lock.close()
    finally:
        client.close()

if __name__ == '__main__':
    publish()
