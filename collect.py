"""CineVault public-feed collector. Disabled sources never trigger network requests."""
import datetime as dt,json,re,urllib.request,urllib.error
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser
from zoneinfo import ZoneInfo
from bs4 import BeautifulSoup
ALLOWED={'leaving-soon.sree.io','ebenappel.github.io'}
UA='CineVaultPublicDepartures/1.0'
def now():return dt.datetime.now(dt.timezone.utc).isoformat()
def read(url):
 p=urlparse(url)
 if p.scheme!='https' or p.hostname not in ALLOWED or p.username or p.password or p.query or p.fragment or p.port:raise ValueError('Unreviewed URL')
 class NoRedirect(urllib.request.HTTPRedirectHandler):
  def redirect_request(self,*args,**kwargs):return None
 req=urllib.request.Request(url,headers={'User-Agent':UA})
 with urllib.request.build_opener(NoRedirect).open(req,timeout=25) as r:
  data=r.read(3000001)
  if len(data)>3000000:raise ValueError('Source exceeds 3 MB')
  return data.decode('utf-8-sig')
def robots(url):
 p=urlparse(url);target=p.scheme+'://'+p.netloc+'/robots.txt'
 try:text=read(target)
 except urllib.error.HTTPError as e:
  if e.code in (404,410):return
  raise
 rp=RobotFileParser();rp.parse(text.splitlines())
 if not rp.can_fetch(UA,url):raise ValueError('robots.txt disallows collection')
 if (rp.crawl_delay(UA) or rp.crawl_delay('*') or 0)>0:raise ValueError('Crawl delay requires administrator review')
def parse(text,s,observed):
 soup=BeautifulSoup(text,'html.parser');root=soup.select_one(s['root_selector'])
 if root is None:raise ValueError('Reviewed root selector failed')
 heading='';items=[]
 for node in root.find_all(['h1','h2','h3','h4','h5','h6','li']):
  if node.name.startswith('h'):
   value=node.get_text(' ',strip=True);heading=value if re.fullmatch(s['heading_pattern'],value,re.I) else '';continue
  if not heading or node.find_parent('li'):continue
  title=node.select_one(s['title_selector'])
  if title is None:raise ValueError('Reviewed title selector failed')
  name=title.get('data-title') or title.get_text(' ',strip=True)
  if not name or len(name)>400:raise ValueError('Invalid title')
  items.append(dict(title=name,year=None,type='unknown',service=s['service'],scope='Scope not specified',dateKind='relative' if re.search(r'\b\d+ days?\b',heading) else 'unknown',date=None,reportedText=heading[:300],sourceId=s['id'],sourceUrl=s['url'],observedAt=observed))
 if not items:raise ValueError('No verified records; refusing an empty replacement')
 if len(items)>5000:raise ValueError('Too many records')
 return items
def collect(config,previous,fetch=read,check=robots):
 items=[];statuses=[]
 for s in config['sources']:
  old=[r for r in previous.get('items',[]) if r.get('sourceId')==s['id']]
  state=dict(id=s['id'],name=s['name'],url=s['url'],status='unverified',checkedAt=None,note='Disabled pending access/reuse and live parser verification.')
  if not all(s.get(k) is True for k in ['enabled','reviewed_reuse','verified_parser']):
   statuses.append(state);items.extend(old);continue
  try:
   if s.get('country')!='AU':raise ValueError('AU region not verified')
   check(s['url']);stamp=now();rows=parse(fetch(s['url']),s,stamp)
   if len(old)>=10 and len(rows)<.4*len(old):raise ValueError('Unexpected mass drop; review needed')
   items.extend(rows);state.update(status='ok',checkedAt=stamp,note=str(len(rows))+' public reports; incomplete coverage.')
  except Exception as e:
   items.extend(old);prior=next((p for p in previous.get('sources',[]) if p.get('id')==s['id']),{})
   state.update(status='error',checkedAt=prior.get('checkedAt'),note=str(e)[:240]+'; previous reports retained.')
  statuses.append(state)
 unique={json.dumps([r.get(k) for k in ['title','year','type','service','scope','dateKind','date','reportedText','sourceId']],ensure_ascii=False):r for r in items}
 today=dt.datetime.now(ZoneInfo('Australia/Sydney')).date().isoformat()
 result=[r for r in unique.values() if r.get('dateKind')!='exact' or r.get('date','9999')>=today]
 if len(result)>5000:raise ValueError('Feed exceeds 5,000 records')
 return dict(schema=1,country='AU',generatedAt=now(),coverage='Experimental public Australian reports only. Coverage is incomplete. Disabled/unverified sources supply no new data. Relative dates are quoted, never converted into guessed dates.',sources=statuses,items=result)
def main():
 url='https://ebenappel.github.io/cinevault-public-departures/departures.json'
 try:
  previous=json.loads(read(url))
  if previous.get('schema')!=1 or previous.get('country')!='AU':raise ValueError('Invalid previously published feed')
 except urllib.error.HTTPError as e:
  if e.code!=404:raise
  previous={}
 result=collect(json.loads(Path('sources.json').read_text()),previous)
 p=Path('site');p.mkdir(exist_ok=True);(p/'departures.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));(p/'.nojekyll').write_text('')
 (p/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>CineVault public feed</title><h1>CineVault public departure reports</h1><p>Experimental. Check source status before relying on reports. No personal app data is hosted.</p><a href="departures.json">Departure feed and source status</a>')
 print(json.dumps({'records':len(result['items']),'sources':{s['id']:s['status'] for s in result['sources']}}))
if __name__=='__main__':main()
