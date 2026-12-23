"""Verify the exported SEZAM feed and every product image after Pages deploy."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit
from urllib.request import Request,urlopen

folder=Path(sys.argv[1]);base=sys.argv[2].rstrip('/')+'/'
url=urlsplit(base)
if url.scheme!='https' or not (url.hostname or '').endswith('.github.io') or url.username or url.password or url.query or url.fragment:raise ValueError('Expected GitHub Pages catalogue URL')
expected=(folder/'catalog.json').read_bytes();data=json.loads(expected)
if data['source']!='sezam.com.pl' or data['status'] not in ['ready','stale']:raise ValueError('No verified catalogue to publish')
version=hashlib.sha256(expected).hexdigest()[:16]
def read(name):
    with urlopen(Request(base+name+'?catalogue='+version,headers={'User-Agent':'SEZAM-catalogue-verification'}),timeout=25) as response:
        if response.status!=200 or urlsplit(response.geturl()).netloc!=url.netloc:raise ValueError('Unexpected public response')
        return response.read(5000000)
if read('catalog.json')!=expected:raise ValueError('Published catalogue does not match this export')
def verify(item):
    for name in item.get('images', [item['image']]):
        if name and hashlib.sha256(read(name)).hexdigest()!=Path(name).stem:raise ValueError('Published image does not match: '+item['id'])
with ThreadPoolExecutor(max_workers=4) as executor:list(executor.map(verify,data['items']))
print('Verified SEZAM catalogue:',len(data['items']),'offers and product images; source date',data['checked_on'])
