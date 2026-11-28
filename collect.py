"""CineVault public-feed collector. Disabled sources never trigger network requests."""
import datetime as dt,json,os,re,urllib.request,urllib.error
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser
from zoneinfo import ZoneInfo
from bs4 import BeautifulSoup
import motn
ALLOWED={'leaving-soon.sree.io','ebenappel.github.io','isitonnetflix.com'}
SERVICE_HOSTS={'www.primevideo.com','primevideo.com'}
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
def service_link(href):
 try:p=urlparse(href or '')
 except ValueError:return None
 if p.scheme!='https' or p.hostname not in SERVICE_HOSTS or p.username or p.password or p.port or not p.path.startswith('/detail/') or len(p.path)>200:return None
 return 'https://'+p.hostname+p.path
def page_stamp(text):
 m=re.search(r'Updated\s+(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:Z|[+-]\d\d:\d\d))',BeautifulSoup(text,'html.parser').get_text(' ',strip=True))
 if not m:return None
 try:return dt.datetime.fromisoformat(m.group(1).replace('Z','+00:00'))
 except ValueError:return None
def parse_ids(root,s,observed):
 rel=re.compile(s['heading_pattern'],re.I);some=re.compile(s['unknown_heading_pattern'],re.I|re.S) if s.get('unknown_heading_pattern') else None
 ids=re.compile(s['item_id_pattern']);kinds={'movie':'movie','tv':'tv'}
 heading='';kind='';days=None;items=[];seen=set()
 for node in root.find_all(['h1','h2','h3','h4','h5','h6','li']):
  if node.name.startswith('h'):
   value=' '.join(node.get_text(' ',strip=True).split());heading='';kind='';days=None
   if rel.fullmatch(value):
    d=re.search(r'\b(\d{1,3}) days?\b',value);heading=value[:300];days=int(d.group(1)) if d else None;kind='relative' if d else 'unknown'
   elif some and some.match(value):heading='Leaving Prime Video soon; exact date not stated by the source';kind='unknown'
   continue
  m=ids.fullmatch(node.get('id') or '')
  if not heading or not m or node.find_parent('li'):continue
  if node['id'] in seen:continue
  a=node.select_one(s['title_selector'])
  if a is None:raise ValueError('Reviewed title selector failed')
  name=' '.join(a.get_text(' ',strip=True).split())
  if not name or len(name)>400:raise ValueError('Invalid title')
  seen.add(node['id'])
  row=dict(title=name,year=None,type=kinds.get(m.group(1),'unknown'),service=s['service'],scope=s.get('scope','Scope not specified'),dateKind=kind,date=None,reportedText=heading,sourceId=s['id'],sourceUrl=s['url'],observedAt=observed)
  if days is not None:row['relativeDays']=days
  link=service_link(a.get('href'))
  if link:row['serviceUrl']=link
  items.append(row)
 return items
def parse_rows(text,s,observed):
 """Multi-country list with one row per title and country; keeps only the configured country and uses the exact last-day date shown."""
 soup=BeautifulSoup(text,'html.parser');rows=soup.select(s['row_selector'])
 if len(rows)<s.get('min_rows',10):raise ValueError('Reviewed row selector found too few rows')
 today=dt.datetime.now(ZoneInfo('Australia/Sydney')).date();kinds={'movie':'movie','series':'tv'}
 items=[];seen=set()
 for row in rows:
  country=row.select_one(s['country_selector']);title=row.select_one(s['title_selector']);when=row.select_one(s['date_selector'])
  if country is None or title is None or when is None:raise ValueError('Reviewed row layout changed')
  place=re.sub(r'[^A-Za-z ]','',country.get_text(' ',strip=True)).strip()
  if place!=s['country_name']:continue
  name=' '.join(title.get_text(' ',strip=True).split())
  if not name or len(name)>400:raise ValueError('Invalid title')
  d=' '.join(when.get_text(' ',strip=True).split())
  if not re.fullmatch(r'\d{4}-\d\d-\d\d',d):raise ValueError('Invalid date')
  day=dt.date.fromisoformat(d)
  if abs((day-today).days)>400:raise ValueError('Implausible date')
  kind_node=row.select_one(s['type_selector']) if s.get('type_selector') else None
  kind=kinds.get(kind_node.get_text(' ',strip=True).lower(),'unknown') if kind_node is not None else 'unknown'
  status_node=row.select_one(s['status_selector']) if s.get('status_selector') else None
  status=' '.join(status_node.get_text(' ',strip=True).split())[:60] if status_node is not None else ''
  key=(name,kind,d)
  if key in seen:continue
  seen.add(key)
  reported='Last day '+d+' per source'+('; '+status if status else '')
  items.append(dict(title=name,year=None,type=kind,service=s['service'],scope=s.get('scope','Scope not specified'),dateKind='exact',date=d,reportedText=reported[:300],sourceId=s['id'],sourceUrl=s['url'],observedAt=observed))
 if len(items)>5000:raise ValueError('Too many records')
 return items
def parse(text,s,observed):
 if s.get('row_selector'):return parse_rows(text,s,observed)
 soup=BeautifulSoup(text,'html.parser');root=soup.select_one(s['root_selector'])
 if root is None:raise ValueError('Reviewed root selector failed')
 if s.get('item_id_pattern'):items=parse_ids(root,s,observed)
 else:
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
def collect(config,previous,fetch=read,check=robots,api=motn.api_get,key=''):
 items=[];statuses=[]
 for s in config['sources']:
  old=[r for r in previous.get('items',[]) if r.get('sourceId')==s['id']]
  state=dict(id=s['id'],name=s['name'],url=s['url'],status='unverified',checkedAt=None,note='Disabled pending access/reuse and live parser verification.')
  if not all(s.get(k) is True for k in ['enabled','reviewed_reuse','verified_parser']):
   statuses.append(state);items.extend(old);continue
  if s.get('min_interval_hours'):
   prior=next((p for p in previous.get('sources',[]) if p.get('id')==s['id']),{})
   try:last=dt.datetime.fromisoformat(prior['checkedAt']) if prior.get('status')=='ok' and prior.get('checkedAt') else None
   except (KeyError,ValueError):last=None
   if last is not None and dt.datetime.now(dt.timezone.utc)-last<dt.timedelta(hours=s['min_interval_hours']):
    statuses.append(prior);items.extend(old);continue
  try:
   if s.get('country')!='AU':raise ValueError('AU region not verified')
   if s.get('api')=='motn-changes':
    stamp=now();rows,info=motn.rows_for(s,stamp,key,get=api,pause=s.get('pause',1.1))
    age=(' API quota used '+str(info.get('x-quota-used','?'))+' of '+str(info.get('x-quota-granted','?'))+'.') if info else ''
   else:
    check(s['url']);stamp=now();html=fetch(s['url']);seen_at=page_stamp(html);age=''
    if seen_at is not None:
     if dt.datetime.now(dt.timezone.utc)-seen_at>dt.timedelta(hours=48):raise ValueError('Source page was last updated more than 48 hours ago')
     age=' Source page updated '+seen_at.astimezone(ZoneInfo('Australia/Sydney')).strftime('%Y-%m-%d %H:%M')+' Sydney time.'
    else:age=' Source page update time was not shown.'
    rows=parse(html,s,stamp)
   if len(old)>=10 and len(rows)<.4*len(old):raise ValueError('Unexpected mass drop; review needed')
   items.extend(rows);state.update(status='ok',checkedAt=stamp,note=str(len(rows))+' public reports; incomplete coverage.'+age+(' Credit: '+s['credit']+'.' if s.get('credit') else ''))
  except Exception as e:
   items.extend(old);prior=next((p for p in previous.get('sources',[]) if p.get('id')==s['id']),{})
   state.update(status='error',checkedAt=prior.get('checkedAt'),note=str(e)[:240]+'; previous reports retained.')
  statuses.append(state)
 unique={json.dumps([r.get(k) for k in ['title','year','type','service','scope','dateKind','date','reportedText','sourceId']],ensure_ascii=False):r for r in items}
 today=dt.datetime.now(ZoneInfo('Australia/Sydney')).date().isoformat()
 result=[r for r in unique.values() if r.get('dateKind')!='exact' or r.get('date','9999')>=today]
 if len(result)>5000:raise ValueError('Feed exceeds 5,000 records')
 return dict(schema=1,country='AU',generatedAt=now(),coverage='Experimental public Australian reports only. Coverage is incomplete. Disabled/unverified sources supply no new data. Relative dates are quoted as reported; the app labels any date estimate as approximate.',sources=statuses,items=result)
def main():
 url='https://ebenappel.github.io/cinevault-public-departures/departures.json'
 try:
  previous=json.loads(read(url))
  if previous.get('schema')!=1 or previous.get('country')!='AU':raise ValueError('Invalid previously published feed')
 except urllib.error.HTTPError as e:
  if e.code!=404:raise
  previous={}
 result=collect(json.loads(Path('sources.json').read_text()),previous,key=os.environ.get('MOTN_API_KEY',''))
 p=Path('site');p.mkdir(exist_ok=True);(p/'departures.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));(p/'.nojekyll').write_text('')
 (p/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>CineVault public feed</title><h1>CineVault public departure reports</h1><p>Experimental. Check source status before relying on reports. No personal app data is hosted.</p><a href="departures.json">Departure feed and source status</a>')
 print(json.dumps({'records':len(result['items']),'sources':{s['id']:s['status'] for s in result['sources']}}))
if __name__=='__main__':main()
