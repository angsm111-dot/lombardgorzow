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
    return dict(zip(TARGETS, [home.encode(), contact.encode(), prices.encode(), js]))

def publish():
    import paramiko

    run = os.environ['GITHUB_RUN_ID'] + '-' + os.environ['GITHUB_RUN_ATTEMPT']
    if not re.fullmatch(r'\d+-\d+', run):
        raise ValueError('Invalid run identifier')
    stage = PRIVATE + '/contact-metals-home-' + run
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
            prepared = prepare(originals)
            sftp.mkdir(stage, 0o700)
            paths = {}
            published = []
            try:
                # The pricing page references the new asset, so publish the asset first.
                for i, name in enumerate(reversed(TARGETS)):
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
