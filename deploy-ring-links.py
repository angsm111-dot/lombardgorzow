"""Update only the mobile Obrączki label on the live JDM site."""

from contextlib import ExitStack
import importlib.util
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET


spec = importlib.util.spec_from_file_location('jdm_blog_overlay', Path(__file__).with_name('deploy-blog-overlay.py'))
jdm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(jdm)

DESTINATION = b'https://obraczkigorzow.pl/'
NAV = re.compile(rb'<nav\b[^>]*\bid="main-nav"[^>]*>.*?</nav>', re.I | re.S)
RING = re.compile(rb'<a\b[^>]*href="' + re.escape(DESTINATION) + rb'"[^>]*>.*?</a>', re.I | re.S)
CAPTION = '<span class="ring-mobile-caption"> – ponad 80 wzorów</span>'.encode()
STYLE = b'<style id="ring-mobile-style">#main-nav .ring-mobile-caption{display:none}@media(max-width:1120px){#main-nav .ring-mobile-caption{display:inline}}</style>'
CATALOG_TEMPLATE = 'assets/sales-template.html'


def rewrite(data):
    nav = NAV.search(data)
    if not nav:
        return data
    links = RING.findall(nav[0])
    if len(links) != 1:
        raise ValueError('Expected one ring link in the navigation')
    if CAPTION in links[0] and STYLE in data:
        return data
    if b'ring-mobile-caption' in data or data.count(b'</head>') != 1:
        raise ValueError('Unexpected mobile menu markup')
    end = nav.start() + nav[0].index(links[0]) + len(links[0]) - len(b'</a>')
    return (data[:end] + CAPTION + data[end:]).replace(b'</head>', STYLE + b'</head>', 1)


def pages(data):
    names = {CATALOG_TEMPLATE}
    for location in ET.fromstring(data).findall('{*}url/{*}loc'):
        url = urlsplit(location.text or '')
        if (url.scheme, url.netloc) != ('https', 'lombardgorzow.com') or url.query or url.fragment:
            raise ValueError('Unexpected URL in the production sitemap')
        if not re.fullmatch(r'/(?:[a-z0-9][a-z0-9-]*/)*', url.path):
            raise ValueError('Unexpected static path in the production sitemap')
        names.add(url.path.lstrip('/') + 'index.html')
    if not 3 <= len(names) <= 150 or not {'index.html', 'obraczki/index.html'} <= names:
        raise ValueError('The production sitemap does not contain the expected pages')
    return sorted(names)


def self_check():
    anchor = '<a href="https://obraczkigorzow.pl/">Obrączki</a>'.encode()
    example = b'<head></head><nav id="main-nav">' + anchor + b'</nav><footer>' + anchor + b'</footer>'
    result = rewrite(example)
    assert result.count(CAPTION) == 1 and CAPTION + b'</a></nav>' in result
    assert result.replace(CAPTION, b'').replace(STYLE, b'') == example
    assert rewrite(result) == result
    assert pages(b'<urlset><url><loc>https://lombardgorzow.com/</loc></url><url><loc>https://lombardgorzow.com/obraczki/</loc></url></urlset>') == [CATALOG_TEMPLATE, 'index.html', 'obraczki/index.html']


def publish():
    import paramiko

    run = os.environ['GITHUB_RUN_ID'] + '-' + os.environ.get('GITHUB_RUN_ATTEMPT', '1')
    if not re.fullmatch(r'[0-9]+-[0-9]+', run):
        raise ValueError('Unexpected workflow identity')
    with ExitStack() as stack:
        client = stack.enter_context(paramiko.SSHClient())
        client.load_host_keys('deploy/jdm_known_hosts_web13')
        client.set_missing_host_key_policy(paramiko.RejectPolicy())
        client.connect('web13.jdm.pl', port=2233, username='vvictgzv', password=os.environ['JDM_PASSWORD'],
                       look_for_keys=False, allow_agent=False, timeout=20, banner_timeout=20, auth_timeout=20)
        sftp = stack.enter_context(client.open_sftp())
        for path in (jdm.PUBLIC, jdm.PRIVATE, jdm.ROOT + '/.sezam-nowa-deploy'):
            jdm.directory(sftp, path)
        lock_in, lock_out, _ = client.exec_command(
            "flock -n /home/vvictgzv/.sezam-nowa-deploy/deployment.lock sh -c 'echo LOCKED; cat >/dev/null'", timeout=20)
        stack.callback(lock_in.close)
        if lock_out.readline().strip() != 'LOCKED':
            raise RuntimeError('Another publication holds the site deployment lock')
        sitemap = jdm.PUBLIC + '/sitemap.xml'
        before_sitemap = jdm.read(sftp, sitemap)
        updates = []
        for name in pages(before_sitemap):
            path = jdm.PUBLIC + '/' + name
            for directory in reversed(PurePosixPath(name).parents):
                if directory != PurePosixPath('.'):
                    jdm.directory(sftp, jdm.PUBLIC + '/' + directory.as_posix())
            if name == 'na-sprzedaz/index.html' and jdm.absent(sftp, path):
                continue  # PHP reads the separately included catalogue HTML template.
            original = jdm.read(sftp, path)
            updated = rewrite(original)
            if name in {'index.html', 'obraczki/index.html', CATALOG_TEMPLATE} and CAPTION not in updated:
                raise ValueError('Expected ring navigation is missing from ' + name)
            if original != updated:
                updates.append((path, original, updated, stat.S_IMODE(sftp.lstat(path).st_mode)))

        staging = jdm.PRIVATE + '/ring-links-' + run
        sftp.mkdir(staging, 0o700)
        staged = set()
        applied = []
        try:
            for index, (path, original, updated, mode) in enumerate(updates):
                for suffix, data in (('new', updated), ('old', original)):
                    temporary = f'{staging}/{index}.{suffix}'
                    staged.add(temporary)
                    jdm.write(sftp, temporary, data, mode)
            for index, (path, original, updated, _) in enumerate(updates):
                if jdm.read(sftp, path) != original:
                    raise RuntimeError('A page changed while preparing publication')
                sftp.posix_rename(f'{staging}/{index}.new', path)
                applied.append(index)
                if jdm.read(sftp, path) != updated:
                    raise RuntimeError('Published HTML differs from the verified update')
            if jdm.read(sftp, sitemap) != before_sitemap:
                raise RuntimeError('The production sitemap changed independently')
        except Exception:
            for index in reversed(applied):
                path, _, updated, _ = updates[index]
                if jdm.read(sftp, path) == updated:
                    sftp.posix_rename(f'{staging}/{index}.old', path)
            raise
        finally:
            for temporary in staged:
                if not jdm.absent(sftp, temporary):
                    sftp.remove(temporary)
            sftp.rmdir(staging)
        print(f'Published only mobile Obrączki captions in {len(updates)} HTML files.')


if __name__ == '__main__':
    self_check()
    if sys.argv[1:] == ['--publish']:
        publish()
    elif sys.argv[1:] != ['--check']:
        raise SystemExit('Specify --check or --publish')
