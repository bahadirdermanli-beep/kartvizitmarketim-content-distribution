import re, json, hashlib, datetime
from pathlib import Path
import requests
from bs4 import BeautifulSoup

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output'; OUT.mkdir(exist_ok=True)
USER_AGENT='KartvizitMarketimContentDraftBot/1.0'

def clean(text):
    return re.sub(r'\\s+',' ',text).strip()

def get_source(url):
    try:
        r=requests.get(url,timeout=25,headers={'User-Agent':USER_AGENT})
        r.raise_for_status()
        soup=BeautifulSoup(r.text,'html.parser')
        for tag in soup(['script','style','nav','footer','header','aside']): tag.decompose()
        title=soup.title.get_text(' ',strip=True) if soup.title else url
        meta=soup.find('meta',attrs={'name':'description'})
        desc=meta.get('content','') if meta else ''
        article=soup.find('article') or soup.find('main') or soup.body or soup
        paragraphs=[clean(p.get_text(' ',strip=True)) for p in article.find_all(['p','h1','h2','h3','li'])]
        paragraphs=[p for p in paragraphs if len(p)>35]
        return {'url':url,'title':clean(title),'description':clean(desc),'text':' '.join(paragraphs)[:5000]}
    except Exception as e:
        return {'url':url,'error':str(e)}

def make_bundle(s):
    if s.get('error') or not s.get('text'): return None
    slug=hashlib.md5(s['url'].encode()).hexdigest()[:10]
    title=s['title']; excerpt=s['description'] or s['text'][:450]; text=s['text'][:1500]
    bundle={
      'source_url':s['url'],'source_title':title,
      'pinterest':{'title':title[:100],'description':f"{excerpt[:400]} Kaynak ve detay: {s['url']}"},
      'tumblr':{'title':title,'draft_note':'Bu kaynak üzerine deneyiminiz, örnekleriniz ve görsel anlatımınızla özgün bir mini rehber hazırlayın. Kaynak: '+s['url'],'source_excerpt':text[:800]},
      'medium':{'working_title':title,'editorial_outline':['Konuya giriş ve okuyucunun ihtiyacı','Özgün örnekler ve pratik öneriler','Uygulama adımları','Sonuç ve kaynak bağlantısı'],'source_url':s['url'],'source_excerpt':text[:1200]},
      'reddit':{'suggested_post_title':title+' – pratik bir rehber','community_post_note':'Topluluk kurallarını kontrol edin; reklam gibi davranmadan katkı sağlayın. Link yalnızca kurallar izin veriyorsa eklenmelidir.','source_url':s['url']},
      'blogger':{'title':title,'adaptation_note':'Kaynak yazıyı kopyalamayın. Yeni örnekler, farklı yapı ve özgün açıklamalarla ayrı bir yazı hazırlayın.','source_url':s['url']}
    }
    return slug,bundle

urls=[]
for line in (ROOT/'sources.txt').read_text(encoding='utf-8').splitlines():
    line=line.strip()
    if line and not line.startswith('#') and line.startswith('http'): urls.append(line)
manifest=[]
for url in urls:
    source=get_source(url); result=make_bundle(source)
    if result:
        slug,bundle=result
        (OUT/f'{slug}.json').write_text(json.dumps(bundle,ensure_ascii=False,indent=2),encoding='utf-8')
        md=f"# Distribution Drafts: {bundle['source_title']}\n\nSource: {bundle['source_url']}\n\n## Pinterest\n**Title:** {bundle['pinterest']['title']}\n\n{bundle['pinterest']['description']}\n\n## Tumblr\n{bundle['tumblr']['draft_note']}\n\n## Medium\n**Working title:** {bundle['medium']['working_title']}\n\n"+'\n'.join('- '+x for x in bundle['medium']['editorial_outline'])+f"\n\nSource notes: {bundle['medium']['source_excerpt']}\n\n## Reddit\n**Suggested title:** {bundle['reddit']['suggested_post_title']}\n\n{bundle['reddit']['community_post_note']}\n\n## Blogger\n{bundle['blogger']['adaptation_note']}\n"
        (OUT/f'{slug}.md').write_text(md,encoding='utf-8')
        manifest.append({'url':url,'title':source['title'],'files':[f'{slug}.json',f'{slug}.md']})
    else: manifest.append({'url':url,'error':source.get('error','No usable content found')})
(OUT/'manifest.json').write_text(json.dumps({'generated_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'items':manifest},ensure_ascii=False,indent=2),encoding='utf-8')
if not urls: (OUT/'README.md').write_text('No source URLs configured yet. Add URLs to sources.txt and rerun the workflow.',encoding='utf-8')
print(f'Processed {len(urls)} source URL(s); see output/manifest.json')
