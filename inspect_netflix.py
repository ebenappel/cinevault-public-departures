"""One-time Netflix source diagnostics only; never publishes departure records or enables a source.
Fetches exactly two URLs once per run: /robots.txt and /leaving-netflix/ on isitonnetflix.com."""
import datetime,json,re,urllib.request,urllib.error
from pathlib import Path
from urllib.parse import urlparse,urljoin
from urllib.robotparser import RobotFileParser
from bs4 import BeautifulSoup
HOST='isitonnetflix.com'
ROOT='https://'+HOST+'/'
PAGE=ROOT+'leaving-netflix/'
UA='CineVaultSourceCheck/1.0'
ALLOWED_PATHS=('/robots.txt','/leaving-netflix/')
def fetch(url):
 p=urlparse(url)
 if p.scheme!='https' or p.hostname!=HOST or p.username or p.password or p.query or p.fragment or p.port or p.path not in ALLOWED_PATHS:raise ValueError('URL outside fixed source-check scope')
 class NoRedirect(urllib.request.HTTPRedirectHandler):
  def redirect_request(self,*a,**kw):return None
 with urllib.request.build_opener(NoRedirect).open(urllib.request.Request(url,headers={'User-Agent':UA}),timeout=25) as response:
  data=response.read(3000001)
  if len(data)>3000000:raise ValueError('Source exceeds 3 MB')
  return data.decode('utf-8-sig')
def chain(node,depth=5):
 out=[];p=node
 for _ in range(depth):
  if not p or not getattr(p,'name',None):break
  out.append({'tag':p.name,'class':p.get('class',[])[:8],'id':str(p.get('id',''))[:100],'dataAttributes':sorted(k for k in p.attrs if str(k).startswith('data-'))[:12]});p=p.parent
 return out
def examine(text):
 soup=BeautifulSoup(text,'html.parser');page_text=soup.get_text(' ',strip=True)
 au=soup.find_all(string=lambda v:bool(v and 'Australia' in v))
 rows=[];seen=set()
 for s in au:
  row=s.find_parent('tr') or s.find_parent('li') or s.parent
  if id(row) in seen:continue
  seen.add(id(row));rows.append(row)
 dates=[]
 for r in rows:
  m=re.search(r'\b(\d{4}-\d\d-\d\d)\b',r.get_text(' ',strip=True))
  if m:dates.append(m.group(1))
 scripts=[{'type':str(s.get('type','')),'id':str(s.get('id','')),'bytes':len(s.string or '')} for s in soup.find_all('script') if s.get('type') in ('application/json','application/ld+json') or s.get('id')=='__NEXT_DATA__']
 links=[]
 for a in soup.select('a[href]'):
  label=a.get_text(' ',strip=True);url=urljoin(PAGE,a['href']);p=urlparse(url)
  if p.scheme!='https' or p.username or p.password:continue
  if re.search(r'terms|privacy|licen[cs]e|contact|about|api|data',label,re.I) or (p.hostname==HOST and re.search(r'australia|/au(/|$)|country',p.path,re.I)):links.append({'label':label[:80],'url':url[:300]})
 lrows=[r for r in soup.select('a.lrow') if 'Australia' in r.get_text(' ',strip=True)]
 samples=[str(r)[:700] for r in lrows[:3]]
 heads=[h.get_text(' ',strip=True)[:120] for h in soup.select('h1,h2,h3')][:8]
 stamp=re.search(r'(?:Updated|updated|checked|Last checked)[^.]{0,80}',page_text)
 ld=[]
 for s in soup.find_all('script',type='application/ld+json'):
  try:
   d=json.loads(s.string or '');ld.append({'type':d.get('@type') if isinstance(d,dict) else 'list','keys':sorted(d)[:15] if isinstance(d,dict) else len(d)})
  except ValueError:ld.append({'type':'unparseable'})
 return {'australiaLrowCount':len(lrows),'australiaRowHtmlSamples':samples,'headings':heads,'updatedText':stamp.group(0)[:120] if stamp else None,'ldJsonSummary':ld,
  'tableCount':len(soup.select('table')),'rowCount':len(soup.select('tr')),'listItemCount':len(soup.select('li')),
  'australiaRowCount':len(rows),'australiaDateRange':[min(dates),max(dates)] if dates else None,
  'australiaRowStructure':[chain(r,4) for r in rows[:3]],'embeddedJsonScripts':scripts[:6],
  'mentionsJustWatchOrTmdb':bool(re.search(r'JustWatch|TMDB',page_text)),'mentionsUpdatedDaily':bool(re.search(r'updated daily',page_text,re.I)),
  'countryOrTermsLinks':links[:15]}
def run():
 report={'checkedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'sourceUrl':PAGE,'purpose':'Diagnostics only; no live source activation','sourceFetched':False,'robotsStatus':'not checked','reuseReview':'Not established; robots access is not a reuse permission.','details':None}
 try:
  try:
   rules=fetch(ROOT+'robots.txt');rp=RobotFileParser();rp.parse(rules.splitlines())
   if not rp.can_fetch(UA,PAGE):raise ValueError('robots.txt disallows this check')
   if (rp.crawl_delay(UA) or rp.crawl_delay('*') or 0)>0:raise ValueError('Crawl delay requires separate review')
   report['robotsStatus']='allows this user agent'
  except urllib.error.HTTPError as e:
   if e.code not in (404,410):raise
   report['robotsStatus']='not present (HTTP '+str(e.code)+'); does not establish reuse permission'
  report['details']=examine(fetch(PAGE));report['sourceFetched']=True
 except Exception as e:report['error']=str(e)[:300]
 path=Path('diagnostics/netflix-source-check.json');path.parent.mkdir(exist_ok=True);path.write_text(json.dumps(report,indent=2));print(json.dumps(report))
if __name__=='__main__':run()
