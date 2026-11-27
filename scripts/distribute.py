import re, json, hashlib, datetime, gzip
from pathlib import Path
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output'; OUT.mkdir(exist_ok=True)
BASE='https://www.kartvizitmarketim.com'
USER_AGENT='KartvizitMarketimContentDraftBot/2.0'
session=requests.Session()
session.headers.update({'User-Agent':USER_AGENT})

def clean(value):
    return re.sub(r'\\s+',' ',value or '').strip()

def fetch(url):
    r=session.get(url,timeout=30); r.raise_for_status()
    return r

def locs_from_xml(url):
    try:
        r=fetch(url)
        raw=r.content
        if url.endswith('.gz') or raw[:2]==b'\\x1f\\x8b': raw=gzip.decompress(raw)
        root=ET.fromstring(raw)
        ns={'sm':'http://www.sitemaps.org/schemas/sitemap/0.9'}
        found=[]
        for node in root.findall('.//sm:loc',ns):
            if node.text: found.append(node.text.strip())
        return found
    except Exception as e:
        print(f'WARN sitemap {url}: {e}')
        return []

def discover_sitemap():
    candidates=[BASE+'/sitemap.xml', BASE+'/sitemap_index.xml', BASE+'/sitemap-index.xml']
    try:
        robots=fetch(BASE+'/robots.txt').text
        candidates += re.findall(r'(?im)^sitemap:\\s*(https?://\\S+)',robots)
    except Exception as e:
        print(f'WARN robots: {e}')
    queue=list(dict.fromkeys(candidates)); seen=set(); urls=[]
    while queue and len(seen)<100:
        sm=queue.pop(0)
        if sm in seen: continue
        seen.add(sm)
        found=locs_from_xml(sm)
        for item in found:
            if item.endswith('.xml') or item.endswith('.xml.gz'):
                if item not in seen: queue.append(item)
            elif urlparse(item).netloc.endswith('kartvizitmarketim.com'):
                urls.append(item)
    return list(dict.fromkeys(urls))

def discover_blog_pages():
    # Blog listing pages may paginate; discover links from listing and follow next/page links.
    found=set()
    queue=[BASE+'/blog']
    visited=set()
    while queue and len(visited)<30:
        url=queue.pop(0)
        if url in visited: continue
        visited.add(url)
        try:
            soup=BeautifulSoup(fetch(url).text,'html.parser')
            for a in soup.select('a[href]'):
                href=a.get('href','').strip()
                if href.startswith('/blog/') and href!='/blog/': found.add(BASE+href)
                elif href.startswith('?') and ('page' in href or 'sayfa' in href): queue.append(BASE+'/blog'+href)
                elif '/blog?' in href and urlparse(BASE+href).netloc.endswith('kartvizitmarketim.com'): queue.append(BASE+href)
        except Exception as e: print(f'WARN blog listing {url}: {e}')
    return found

def classify(url):
    path=urlparse(url).path.lower()
    if '/blog/' in path: return 'blog'
    if path.endswith('.html') or '/kategori/' in path or '/category/' in path: return 'product_or_category'
    return 'page'

def get_source(url):
    try:
        soup=BeautifulSoup(fetch(url).text,'html.parser')
        for tag in soup(['script','style','nav','footer','header','aside','form']): tag.decompose()
        title=soup.title.get_text(' ',strip=True) if soup.title else url
        h1=soup.find('h1')
        if h1: title=h1.get_text(' ',strip=True)
        meta=soup.find('meta',attrs={'name':'description'})
        desc=meta.get('content','') if meta else ''
        article=soup.find('article') or soup.find('main') or soup.body or soup
        paragraphs=[clean(p.get_text(' ',strip=True)) for p in article.find_all(['p','h1','h2','h3','li'])]
        paragraphs=[p for p in paragraphs if len(p)>35]
        text=' '.join(paragraphs)[:6000]
        return {'url':url,'type':classify(url),'title':clean(title),'description':clean(desc),'text':text}
    except Exception as e:
        return {'url':url,'error':str(e)}

def make_bundle(s):
    if s.get('error') or not s.get('text'): return None
    slug=hashlib.md5(s['url'].encode()).hexdigest()[:10]
    title=s['title']; excerpt=s['description'] or s['text'][:450]; text=s['text'][:1800]
    bundle={
      'source_url':s['url'],'source_type':s['type'],'source_title':title,
      'pinterest':{'title':title[:100],'description':f"{excerpt[:400]} Kaynak ve detay: {s['url']}"},
      'tumblr':{'title':title,'draft_note':'Bu kaynak üzerine deneyiminiz, örnekleriniz ve görsel anlatımınızla özgün bir mini rehber hazırlayın. Kaynak: '+s['url'],'source_excerpt':text[:900]},
      'medium':{'working_title':title,'editorial_outline':['Konuya giriş ve okuyucunun ihtiyacı','Ürünün/kategorinin veya konunun ayırt edici yönleri','Özgün örnekler ve pratik öneriler','Sonuç ve ilgili kaynak bağlantısı'],'source_url':s['url'],'source_excerpt':text[:1400]},
      'reddit':{'suggested_post_title':title+' – pratik bir rehber','community_post_note':'Topluluk kurallarını kontrol edin; reklama kaçmadan gerçek katkı sağlayın. Link yalnızca kurallar izin veriyorsa eklenmelidir.','source_url':s['url']},
      'blogger':{'title':title,'adaptation_note':'Kaynağı kopyalamayın. Yeni örnekler, farklı yapı ve özgün açıklamalarla ayrı bir yazı hazırlayın.','source_url':s['url']}
    }
    return slug,bundle

urls=[]
for line in (ROOT/'sources.txt').read_text(encoding='utf-8').splitlines():
    line=line.strip()
    if line and not line.startswith('#') and line.startswith('http'): urls.append(line)
if not urls:
    urls=discover_sitemap()
    urls.extend(discover_blog_pages())
urls=list(dict.fromkeys(urls))
# Avoid search/query/cart/checkout and other non-content URLs.
blocked=('/sepet','/odeme','/hesabim','/arama','?','/uye','/giris')
urls=[u for u in urls if not any(x in u.lower() for x in blocked)]
manifest=[]
for i,url in enumerate(urls,1):
    source=get_source(url); result=make_bundle(source)
    if result:
        slug,bundle=result
        (OUT/f'{slug}.json').write_text(json.dumps(bundle,ensure_ascii=False,indent=2),encoding='utf-8')
        md=f"# Dağıtım Taslakları: {bundle['source_title']}\\n\\nTür: {bundle['source_type']}\\nKaynak: {bundle['source_url']}\\n\\n## Pinterest\\n**Başlık:** {bundle['pinterest']['title']}\\n\\n{bundle['pinterest']['description']}\\n\\n## Tumblr\\n{bundle['tumblr']['draft_note']}\\n\\n## Medium\\n**Çalışma başlığı:** {bundle['medium']['working_title']}\\n\\n"+'\\n'.join('- '+x for x in bundle['medium']['editorial_outline'])+f"\\n\\nKaynak notları: {bundle['medium']['source_excerpt']}\\n\\n## Reddit\\n**Önerilen başlık:** {bundle['reddit']['suggested_post_title']}\\n\\n{bundle['reddit']['community_post_note']}\\n\\n## Blogger\\n{bundle['blogger']['adaptation_note']}\\n"
        (OUT/f'{slug}.md').write_text(md,encoding='utf-8')
        manifest.append({'url':url,'title':source['title'],'type':source['type'],'files':[f'{slug}.json',f'{slug}.md']})
    else: manifest.append({'url':url,'error':source.get('error','No usable content found')})
(OUT/'manifest.json').write_text(json.dumps({'generated_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'discovered_url_count':len(urls),'successful':sum(1 for x in manifest if 'files' in x),'items':manifest},ensure_ascii=False,indent=2),encoding='utf-8')
if not urls: (OUT/'README.md').write_text('No content URLs found in sitemap, blog listing, or sources.txt.',encoding='utf-8')
print(f'Discovered {len(urls)} content URL(s); successfully prepared {sum(1 for x in manifest if "files" in x)} draft bundle(s). See output/manifest.json')
