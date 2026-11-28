"""Movie of the Night (Streaming Availability API) expiring-titles source for Australia.
The API key comes from the MOTN_API_KEY environment variable and is only ever sent to api.movieofthenight.com."""
import datetime as dt,json,re,time,urllib.request,urllib.error
from urllib.parse import urlencode,urlparse
from zoneinfo import ZoneInfo
HOST='api.movieofthenight.com'
PATH='/v4/changes'
UA='CineVaultPublicDepartures/1.0'
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**kw):return None
def api_get(params,key):
 url='https://'+HOST+PATH+'?'+urlencode(params);p=urlparse(url)
 if p.hostname!=HOST or p.path!=PATH or p.username or p.password or p.port or p.fragment:raise ValueError('Unreviewed API URL')
 req=urllib.request.Request(url,headers={'User-Agent':UA,'X-API-Key':key,'Accept':'application/json'})
 try:
  with urllib.request.build_opener(NoRedirect).open(req,timeout=25) as r:
   data=r.read(3000001)
   if len(data)>3000000:raise ValueError('API response exceeds 3 MB')
   heads={k.lower():v for k,v in r.headers.items()}
   return json.loads(data.decode('utf-8')),heads
 except urllib.error.HTTPError as e:raise ValueError('API error HTTP '+str(e.code)) from None
def deep_link(href,domains):
 try:p=urlparse(href or '')
 except ValueError:return None
 host=(p.hostname or '').lower()
 if p.scheme!='https' or p.username or p.password or p.port or not host or len(href)>300:return None
 if not any(host==d or host.endswith('.'+d) for d in domains):return None
 return 'https://'+host+p.path
def rows_for(s,observed,key,get=api_get,pause=1.1):
 """Return (rows,info). Only subscription 'expiring' changes with an exact timestamp are kept."""
 if not key:raise ValueError('MOTN_API_KEY is not available to this job')
 today=dt.datetime.now(ZoneInfo('Australia/Sydney')).date();rows=[];seen=set();info={};kinds={'movie':'movie','series':'tv'}
 for catalog in s['catalogs']:
  cursor=None;pages=0
  while True:
   pages+=1
   if pages>s.get('max_pages',4):raise ValueError('Too many result pages; review needed')
   params={'country':'au','catalogs':catalog,'change_type':'expiring','item_type':'show','include_unknown_dates':'false'}
   if cursor:params['cursor']=cursor
   page,heads=get(params,key)
   if not isinstance(page,dict) or not isinstance(page.get('changes'),list) or not isinstance(page.get('shows'),dict):raise ValueError('Unexpected API response shape')
   for k in ('x-quota-used','x-quota-granted'):
    if k in heads:info[k]=heads[k]
   for c in page['changes']:
    if not isinstance(c,dict) or c.get('changeType')!='expiring' or c.get('itemType')!='show' or c.get('streamingOptionType')!='subscription':continue
    svc=c.get('service') or {}
    if svc.get('id')!=s['service_id']:continue
    ts=c.get('timestamp')
    if not isinstance(ts,int):continue
    show=page['shows'].get(str(c.get('showId'))) or {}
    title=' '.join(str(show.get('title') or '').split())
    if not title or len(title)>400:raise ValueError('Invalid title in API response')
    day=dt.datetime.fromtimestamp(ts,ZoneInfo('Australia/Sydney')).date()
    if abs((day-today).days)>60:raise ValueError('Implausible expiry date in API response')
    kind=kinds.get(c.get('showType'),'unknown')
    year=show.get('releaseYear') if kind=='movie' else show.get('firstAirYear')
    year=year if isinstance(year,int) and 1800<=year<=2200 else None
    key_=(str(c.get('showId')),day)
    if key_ in seen:continue
    seen.add(key_)
    row=dict(title=title,year=year,type=kind,service=s['service'],scope=s.get('scope','Scope not specified'),dateKind='exact',date=day.isoformat(),reportedText=('Last day '+day.isoformat()+' per Movie of the Night')[:300],sourceId=s['id'],sourceUrl=s['url'],observedAt=observed)
    link=deep_link(c.get('link'),s.get('link_domains',[]))
    if link:row['serviceUrl']=link
    rows.append(row)
   if not page.get('hasMore'):break
   cursor=page.get('nextCursor')
   if not cursor:raise ValueError('API reported more pages without a cursor')
   time.sleep(pause)
 if len(rows)>5000:raise ValueError('Too many records')
 return rows,info
