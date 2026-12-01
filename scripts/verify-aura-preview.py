"""Verify the exact public gallery release after a GitHub Pages deployment."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def verify(folder, base):
    folder=Path(folder)
    base=base.rstrip('/')+'/'
    address=urlsplit(base)
    if (address.scheme!='https' or not (address.hostname or '').endswith('.github.io')
        or address.username or address.password or address.query or address.fragment):
        raise ValueError('Expected a public HTTPS GitHub Pages URL.')
    expected=json.loads((folder/'gallery.json').read_text())
    if address.path!=expected['basePath']:
        raise ValueError('The deployed URL has a different base path.')

    def read(name):
        request=Request(base+name+'?release='+expected['release'],headers={
            'User-Agent':'SEZAM-gallery-verification','Cache-Control':'no-cache'})
        with urlopen(request,timeout=25) as response:
            final=urlsplit(response.geturl())
            if response.status!=200 or final.netloc!=address.netloc or not final.path.startswith(address.path):
                raise ValueError('Unexpected public response: '+name)
            data=response.read(1000000)
            if len(data)>=1000000:raise ValueError('Oversized public response: '+name)
            return data

    # Pages may take a few seconds to expose a newly deployed artifact.
    last=None
    for attempt in range(7):
        try:
            actual=json.loads(read('gallery.json'))
            if actual['release']!=expected['release'] or actual['sha256']!=expected['sha256']:
                raise ValueError('GitHub Pages is serving another release.')
            last=None
            break
        except (OSError,ValueError,KeyError) as error:
            last=error
            if attempt<6:time.sleep(5)
    if last:raise last

    def check(item):
        name,digest=item
        if PurePosixPath(name).is_absolute() or '..' in PurePosixPath(name).parts:
            raise ValueError('Invalid gallery path.')
        if hashlib.sha256((folder/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('Local artifact changed: '+name)
        # Pages consumes .nojekyll as configuration, not as a web document.
        if name=='.nojekyll':return
        for attempt in range(3):
            try:
                if hashlib.sha256(read(name)).hexdigest()!=digest:
                    raise ValueError('Public file has a different hash: '+name)
                return
            except (OSError,ValueError):
                if attempt==2:raise
                time.sleep(2)

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(check,expected['sha256'].items()))
    print(json.dumps({'status':'verified','url':base,'release':expected['release'],
        'designs':len(expected['designs']),'pagesPerDesign':len(expected['pages']),
        'publicHttp':200,'verifiedFiles':len(expected['sha256'])-1}))


if __name__=='__main__':
    verify(sys.argv[1],sys.argv[2])
