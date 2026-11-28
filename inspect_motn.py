"""One-time Movie of the Night (Streaming Availability API) diagnostics only.
Never publishes departure records or enables a source. Reads the API key from the MOTN_API_KEY
environment variable (a GitHub Actions secret) and sends it only to api.movieofthenight.com.
The report holds counts, service ids and date ranges, never titles, never the key."""
import datetime as dt,json,os,time,urllib.request,urllib.error
from pathlib import Path
from urllib.parse import urlencode,urlparse
from zoneinfo import ZoneInfo
HOST='api.movieofthenight.com'
BASE='https://'+HOST+'/v4'
UA='CineVaultSourceCheck/1.0'
COUNTRY='au'
ALLOWED_PATHS=('/v4/countries/au','/v4/changes')
MAX_SERVICES=20
class Redirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**kw):return None
def api_get(path,params,key):
 url=BASE+path+('?'+urlencode(params) if params else '')
 p=urlparse(url)
 if p.scheme!='https' or p.hostname!=HOST or p.username or p.password or p.port or p.fragment or p.path not in ALLOWED_PATHS:raise ValueError('URL outside fixed source-check scope')
 req=urllib.request.Request(url,headers={'User-Agent':UA,'X-API-Key':key,'Accept':'application/json'})
 with urllib.request.build_opener(Redirect).open(req,timeout=25) as r:
  data=r.read(3000001)
  if len(data)>3000000:raise ValueError('Response exceeds 3 MB')
  heads={k.lower():v for k,v in r.headers.items() if 'ratelimit' in k.lower() or 'quota' in k.lower() or k.lower()=='retry-after'}
  return json.loads(data.decode('utf-8')),heads
def clean(text,key):
 t=str(text)
 return t.replace(key,'[key]') if key else t
def types_of(service):
 v=service.get('streamingOptionTypes')
 if isinstance(v,dict):return sorted(k for k,x in v.items() if x)
 if isinstance(v,list):return sorted(str(x) for x in v)
 return []
def day(ts):return dt.datetime.fromtimestamp(ts,ZoneInfo('Australia/Sydney')).date().isoformat()
def summarise(page):
 ch=page.get('changes') or []
 stamps=[c['timestamp'] for c in ch if isinstance(c.get('timestamp'),int)]
 kinds={}
 for c in ch:kinds[c.get('showType','?')]=kinds.get(c.get('showType','?'),0)+1
 return {'firstPageCount':len(ch),'hasMore':bool(page.get('hasMore')),'withExactDate':len(stamps),'withoutDate':len(ch)-len(stamps),'earliest':day(min(stamps)) if stamps else None,'latest':day(max(stamps)) if stamps else None,'showTypes':kinds,'hasLink':sum(1 for c in ch if c.get('link')),'hasTitleInShows':sum(1 for c in ch if (page.get('shows') or {}).get(str(c.get('showId')),{}).get('title'))}
def run(get=api_get,pause=1.1):
 key=os.environ.get('MOTN_API_KEY','').strip()
 report={'checkedAt':dt.datetime.now(dt.timezone.utc).isoformat(),'api':BASE,'country':COUNTRY,'purpose':'Diagnostics only; no live source activation','keyPresent':bool(key),'requests':0,'rateLimitHeaders':{},'services':[],'reuseReview':'Not established; attribution wording and terms must be reviewed by the owner.'}
 try:
  if not key:raise ValueError('MOTN_API_KEY secret is not available to this workflow')
  report['requests']+=1;data,heads=get('/countries/'+COUNTRY,None,key);report['rateLimitHeaders'].update(heads)
  services=data.get('services') or []
  report['countryName']=data.get('name');report['serviceCount']=len(services)
  for s in services[:MAX_SERVICES]:
   sid=str(s.get('id') or '');entry={'serviceId':sid,'name':str(s.get('name') or '')[:60],'streamingOptionTypes':types_of(s),'addonCount':len(s.get('addons') or [])}
   if 'subscription' in entry['streamingOptionTypes'] and sid:
    time.sleep(pause)
    try:
     report['requests']+=1;page,heads=get('/changes',{'country':COUNTRY,'catalogs':sid+'.subscription','change_type':'expiring','item_type':'show','include_unknown_dates':'true'},key);report['rateLimitHeaders'].update(heads)
     entry['expiring']=summarise(page)
    except urllib.error.HTTPError as e:entry['expiring']={'error':'HTTP '+str(e.code)}
    except Exception as e:entry['expiring']={'error':clean(e,key)[:200]}
   else:entry['expiring']={'skipped':'no subscription option'}
   report['services'].append(entry)
 except urllib.error.HTTPError as e:report['error']='HTTP '+str(e.code)+' from the API'
 except Exception as e:report['error']=clean(e,key)[:300]
 return report
def main():
 report=run()
 path=Path('diagnostics/motn-source-check.json');path.parent.mkdir(exist_ok=True);path.write_text(json.dumps(report,indent=2));print(json.dumps(report))
if __name__=='__main__':main()
