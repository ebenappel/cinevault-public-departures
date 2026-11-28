"""One-time source diagnostics only; never publishes departure records or enables a source."""
import datetime,json,re,urllib.request,urllib.error
from pathlib import Path
from urllib.parse import urlparse,urljoin
from urllib.robotparser import RobotFileParser
from bs4 import BeautifulSoup
ROOT='https://leaving-soon.sree.io/'
UA='CineVaultSourceCheck/1.0'
def fetch(url):
 p=urlparse(url)
 if p.scheme!='https' or p.hostname!='leaving-soon.sree.io' or p.username or p.password or p.query or p.fragment or p.port or p.path not in ('/','/robots.txt'):raise ValueError('URL outside fixed source-check scope')
 class NoRedirect(urllib.request.HTTPRedirectHandler):
  def redirect_request(self,*a,**kw):return None
 with urllib.request.build_opener(NoRedirect).open(urllib.request.Request(url,headers={'User-Agent':UA}),timeout=25) as response:
  data=response.read(3000001)
  if len(data)>3000000:raise ValueError('Source exceeds 3 MB')
  return data.decode('utf-8-sig')
def examine(text):
 soup=BeautifulSoup(text,'html.parser');labels=[h.get_text(' ',strip=True) for h in soup.select('h1,h2,h3,h4,h5,h6')]
 groups=[s[:160] for s in labels if re.fullmatch(r'Leaves Prime Video in \d+ days?',s,re.I)]
 contexts=[]
 for known in ('The Terminator','Death in Paradise'):
  hit=soup.find(string=lambda v:bool(v and known in v))
  if hit is None:continue
  chain=[];p=hit.parent
  for _ in range(5):
   if not p or not getattr(p,'name',None):break
   chain.append({'tag':p.name,'class':p.get('class',[])[:8],'id':str(p.get('id',''))[:100]});p=p.parent
  contexts.append({'knownTitle':known,'ancestors':chain})
 links=[]
 for link in soup.select('a[href]'):
  label=link.get_text(' ',strip=True)
  if not re.search(r'terms|privacy|licen[cs]e|contact|about',label,re.I):continue
  url=urljoin(ROOT,link['href']);p=urlparse(url)
  if p.scheme=='https' and not p.username and not p.password:links.append({'label':label[:80],'url':url[:500]})
 return {'mainCount':len(soup.select('main')),'listItemCount':len(soup.select('li')),'configuredTitleSelectorCount':len(soup.select('[data-title]')),'relativeHeadingCount':len(groups),'relativeHeadingExamples':groups[:4],'titleContexts':contexts,'termsOrContactLinks':links[:10]}
def run():
 report={'checkedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'sourceUrl':ROOT,'purpose':'Diagnostics only; no live source activation','sourceFetched':False,'robotsStatus':'not checked','reuseReview':'Not established; robots access is not a reuse permission.','details':None}
 try:
  try:
   rules=fetch(ROOT+'robots.txt');rp=RobotFileParser();rp.parse(rules.splitlines())
   if not rp.can_fetch(UA,ROOT):raise ValueError('robots.txt disallows this check')
   if (rp.crawl_delay(UA) or rp.crawl_delay('*') or 0)>0:raise ValueError('Crawl delay requires separate review')
   report['robotsStatus']='allows this user agent'
  except urllib.error.HTTPError as e:
   if e.code not in (404,410):raise
   report['robotsStatus']='not present (HTTP '+str(e.code)+'); does not establish reuse permission'
  report['details']=examine(fetch(ROOT));report['sourceFetched']=True
 except Exception as e:report['error']=str(e)[:300]
 path=Path('diagnostics/source-check.json');path.parent.mkdir(exist_ok=True);path.write_text(json.dumps(report,indent=2));print(json.dumps(report))
if __name__=='__main__':run()
