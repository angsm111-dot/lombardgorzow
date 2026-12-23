"""Read the public SEZAM listing; publish only a complete validated catalogue.

No OLX API, credentials, protection bypass or source changes. Any HTTP failure
leaves the previous export intact. Run on the website's scheduled publishing host.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import tempfile
from urllib.parse import urljoin,urlsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler
from zoneinfo import ZoneInfo
from lxml import html
from PIL import Image,ImageOps

SOURCE='https://sezam.com.pl/na-sprzedaz/'

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise ValueError('redirect_not_permitted')

def read(url,limit=2500000):
    address=urlsplit(url)
    if address.scheme!='https' or address.hostname!='sezam.com.pl' or address.username or address.password:raise ValueError('invalid_source_url')
    with build_opener(NoRedirect).open(Request(url,headers={'User-Agent':'SEZAM-public-catalog/1.0','Accept':'text/html,image/*'}),timeout=25) as response:
        if response.status!=200 or response.geturl()!=url:raise ValueError('unexpected_source_response')
        body=response.read(limit+1)
        if len(body)>limit:raise ValueError('source_too_large')
        return body

def listing(body):
    tree=html.document_fromstring(body,parser=html.HTMLParser(encoding='utf-8'))
    if tree.xpath('//meta[@name="robots" and contains(@content,"noindex")]'):raise ValueError('source_not_catalogue')
    rows=tree.xpath('//*[contains(concat(" ",normalize-space(@class)," ")," catalog-card ")]')
    heading=tree.xpath('//*[contains(concat(" ",normalize-space(@class)," ")," catalog-results-heading ")]/p/text()')
    if len(heading)!=1:raise ValueError('missing_source_count')
    count=int(re.search(r'\d+',heading[0]).group())
    if count!=len(rows) or count>5000:raise ValueError('incomplete_source_listing')
    dates=tree.xpath('//*[contains(concat(" ",normalize-space(@class)," ")," catalog-read-date ")]/text()')
    match=re.search(r'\d{4}-\d{2}-\d{2}',' '.join(dates))
    if not match:raise ValueError('missing_source_date')
    checked=match.group();datetime.strptime(checked,'%Y-%m-%d')
    links=[]
    for row in rows:
        values=row.xpath('./a/@href')
        if len(values)!=1:raise ValueError('invalid_product_link')
        address=urljoin(SOURCE,values[0]);parsed=urlsplit(address)
        if (parsed.scheme!='https' or parsed.netloc!='sezam.com.pl' or parsed.fragment
                or not re.fullmatch(r'/na-sprzedaz/[a-z0-9-]+/',parsed.path)
                or parsed.query and not re.fullmatch(r'v=[a-f0-9]{12,64}',parsed.query)):
            raise ValueError('invalid_product_link')
        links.append(address)
    if len(set(links))!=len(links):raise ValueError('duplicate_product_link')
    return checked,links

def product(body,address):
    tree=html.document_fromstring(body,parser=html.HTMLParser(encoding='utf-8'));objects=[]
    for raw in tree.xpath('//script[@type="application/ld+json"]/text()'):
        value=json.loads(raw);objects.extend(value if isinstance(value,list) else [value])
    candidates=[v for v in objects if isinstance(v,dict) and v.get('@type')=='Product']
    if len(candidates)!=1:raise ValueError('missing_product_data')
    p=candidates[0];offer=p.get('offers',{});title=p.get('name');identifier=p.get('sku')
    if not isinstance(title,str) or not title or len(title)>1000 or not isinstance(identifier,str) or not re.fullmatch('ID[a-z0-9]+',identifier,re.I):raise ValueError('invalid_product')
    # SEZAM versions its public links with ?v=<catalogue hash>; JSON-LD uses
    # the stable canonical URL. Keep the version on the request, not identity.
    if offer.get('url')!=address.split('?',1)[0] or offer.get('priceCurrency')!='PLN':raise ValueError('invalid_product_offer')
    price=float(offer['price'])
    if not 0<price<=1000000000:raise ValueError('invalid_price')
    links=[v for v in tree.xpath('//a/@href') if urlsplit(v).hostname=='www.olx.pl' and urlsplit(v).scheme=='https' and '/oferta/' in urlsplit(v).path and not urlsplit(v).username and not urlsplit(v).password]
    if not links:raise ValueError('missing_olx_link')
    images = p.get('image')
    if isinstance(images, str):
        images = [images]
    if not isinstance(images, list) or not 1 <= len(images) <= 30:
        raise ValueError('invalid_gallery')
    for image in images:
        if not isinstance(image,str) or not re.fullmatch(r'https://sezam\.com\.pl/assets/[A-Za-z0-9_.-]+\.(?:jpg|jpeg|png|webp)',image):
            raise ValueError('invalid_product_image')
    categories=tree.xpath('//*[contains(concat(" ",normalize-space(@class)," ")," catalog-product ")]/preceding-sibling::p[1]/a[last()]/text()')
    category=categories[0].strip() if categories else 'Przedmioty SEZAM'
    until=offer.get('priceValidUntil')
    if until is not None:datetime.strptime(until,'%Y-%m-%d')
    return {'id':identifier,'title':title,'description':str(p.get('description','')),'category':category,'url':links[0],'image':images[0],'images':images,'price':price,'price_valid_until':until}

def sync(output,fetch=read):
    checked,links=listing(fetch(SOURCE));today=datetime.now(ZoneInfo('Europe/Warsaw')).date().isoformat()
    if checked>today:raise ValueError('future_source_date')
    items=[];images={};ids=set()
    for address in links:
        item=product(fetch(address),address)
        if item['id'] in ids:raise ValueError('duplicate_product_id')
        ids.add(item['id'])
        items.append(item)

    def convert(url):
        raw = fetch(url, 12000000)
        with Image.open(BytesIO(raw)) as original:
            if original.width * original.height > 60000000:
                raise ValueError('image_too_large')
            picture = ImageOps.exif_transpose(original).convert('RGB')
            picture.thumbnail((640, 640))
            target = BytesIO()
            picture.save(target, 'WEBP', quality=72, method=6)
            data = target.getvalue()
        return 'images/' + hashlib.sha256(data).hexdigest() + '.webp', data

    urls = dict.fromkeys(url for item in items for url in item['images'])
    with ThreadPoolExecutor(max_workers=3) as pool:
        for url, (name, data) in zip(urls, pool.map(convert, urls)):
            images[name] = data
            urls[url] = name
    for item in items:
        item['images'] = list(dict.fromkeys(urls[url] for url in item['images']))
        item['image'] = item['images'][0]
    state={'source':'sezam.com.pl','status':'ready' if checked==today else 'stale','checked_on':checked,'updated_at':datetime.now(ZoneInfo('UTC')).isoformat(),'items':items}
    # No writes until every listing, offer and image has been checked.
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    for name,data in images.items():
        target=output/name;target.parent.mkdir(exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as temp:temp.write(data);tmp=Path(temp.name)
        tmp.replace(target)
    target=output/'catalog.json'
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=output,delete=False) as temp:json.dump(state,temp,ensure_ascii=False,separators=(',',':'));tmp=Path(temp.name)
    tmp.replace(target)
    print(json.dumps({'status':state['status'],'source':'sezam.com.pl','count':len(items),'checked_on':checked}))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True,type=Path);args=parser.parse_args()
    try:sync(args.output)
    except Exception as error:
        # Never log response bodies or authentication material.
        from urllib.error import HTTPError
        code=f'http_{error.code}' if isinstance(error,HTTPError) else str(error) if isinstance(error,ValueError) and re.fullmatch('[a-z_]+',str(error)) else 'source_unavailable'
        # Also expose the sanitized reason through the Actions Checks API.
        # Some environments cannot download the separate Actions log archive.
        import os
        if os.environ.get('GITHUB_ACTIONS')=='true':print(f'::error title=Katalog SEZAM::Nie zaktualizowano katalogu: {code}')
        print(json.dumps({'status':'not_updated','reason':code}));raise SystemExit(1)
