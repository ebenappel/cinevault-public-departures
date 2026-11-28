import unittest,datetime as dt
from zoneinfo import ZoneInfo
import motn
from collect import collect,now
def day(n):return (dt.datetime.now(ZoneInfo('Australia/Sydney')).date()+dt.timedelta(days=n))
def ts(n):return int(dt.datetime(day(n).year,day(n).month,day(n).day,12,0,tzinfo=ZoneInfo('Australia/Sydney')).timestamp())
HBO=dict(id='motn-hbo-au',name='Movie of the Night: HBO Max (Australia)',url='https://www.movieofthenight.com/about/api',country='AU',service='HBO Max',scope='Australia, subscription catalog',enabled=True,reviewed_reuse=True,verified_parser=True,api='motn-changes',service_id='hbo',catalogs=['hbo.subscription'],link_domains=['hbomax.com','max.com'],min_interval_hours=20,credit='Streaming availability information is provided by Streaming Availability API by Movie of the Night (https://www.movieofthenight.com/about/api)',pause=0)
def change(sid,n,kind='movie',svc='hbo',opt='subscription',ct='expiring',link='https://play.hbomax.com/show/abc?x=1',stamp='auto'):
 c={'changeType':ct,'itemType':'show','showId':sid,'showType':kind,'service':{'id':svc,'name':svc},'streamingOptionType':opt,'link':link}
 if stamp=='auto':c['timestamp']=ts(n)
 elif stamp is not None:c['timestamp']=stamp
 return c
def page(changes,shows=None,more=False,cursor=None):
 shows=shows if shows is not None else {c['showId']:{'title':'Title '+c['showId'],'releaseYear':1999,'firstAirYear':2005} for c in changes}
 p={'changes':changes,'shows':shows,'hasMore':more}
 if cursor:p['nextCursor']=cursor
 return p
def getter(pages,log=None):
 it=iter(pages)
 def g(params,key):
  if log is not None:log.append((dict(params),key))
  return next(it),{'x-quota-used':'15','x-quota-granted':'1000'}
 return g
class Tests(unittest.TestCase):
 def test_rows_exact_dates_and_types(self):
  rows,info=motn.rows_for(HBO,now(),'k',get=getter([page([change('1',2),change('2',5,'series')])]),pause=0)
  by={r['title']:r for r in rows};a=by['Title 1'];b=by['Title 2']
  self.assertEqual((a['type'],a['dateKind'],a['date'],a['service'],a['year']),('movie','exact',day(2).isoformat(),'HBO Max',1999))
  self.assertEqual((b['type'],b['year']),('tv',2005));self.assertIn('per Movie of the Night',a['reportedText']);self.assertEqual(info['x-quota-used'],'15')
  self.assertEqual(a['serviceUrl'],'https://play.hbomax.com/show/abc');self.assertNotIn('relativeDays',a)
 def test_filters(self):
  ch=[change('1',2),change('2',2,svc='netflix'),change('3',2,opt='addon'),change('4',2,ct='new'),change('5',2,stamp=None),change('6',2,link='https://evil.example/x'),change('7',2,link='http://play.hbomax.com/x')]
  rows,_=motn.rows_for(HBO,now(),'k',get=getter([page(ch)]),pause=0)
  self.assertEqual(sorted(r['title'] for r in rows),['Title 1','Title 6','Title 7'])
  by={r['title']:r for r in rows};self.assertIn('serviceUrl',by['Title 1']);self.assertNotIn('serviceUrl',by['Title 6']);self.assertNotIn('serviceUrl',by['Title 7'])
 def test_duplicates_collapsed(self):
  rows,_=motn.rows_for(HBO,now(),'k',get=getter([page([change('1',2),change('1',2)])]),pause=0);self.assertEqual(len(rows),1)
 def test_pagination_passes_cursor(self):
  log=[];rows,_=motn.rows_for(HBO,now(),'k',get=getter([page([change('1',1)],more=True,cursor='c1:2'),page([change('2',2)])],log),pause=0)
  self.assertEqual(len(rows),2);self.assertNotIn('cursor',log[0][0]);self.assertEqual(log[1][0]['cursor'],'c1:2')
  p=log[0][0];self.assertEqual((p['country'],p['catalogs'],p['change_type'],p['item_type'],p['include_unknown_dates']),('au','hbo.subscription','expiring','show','false'))
 def test_page_cap_and_missing_cursor(self):
  with self.assertRaises(ValueError):motn.rows_for(dict(HBO,max_pages=2),now(),'k',get=getter([page([change('1',1)],more=True,cursor='a')]*5),pause=0)
  with self.assertRaises(ValueError):motn.rows_for(HBO,now(),'k',get=getter([page([change('1',1)],more=True)]),pause=0)
 def test_bad_shapes_refused(self):
  for bad in [{'changes':'x','shows':{}},{'changes':[],'shows':[]},[1]]:
   with self.assertRaises(ValueError):motn.rows_for(HBO,now(),'k',get=getter([bad]),pause=0)
  with self.assertRaises(ValueError):motn.rows_for(HBO,now(),'k',get=getter([page([change('1',1)],shows={'1':{}})]),pause=0)
  with self.assertRaises(ValueError):motn.rows_for(HBO,now(),'k',get=getter([page([change('1',200)])]),pause=0)
 def test_missing_key_refused(self):
  with self.assertRaises(ValueError):motn.rows_for(HBO,now(),'',get=lambda p,k:self.fail('must not call'),pause=0)
 def test_empty_is_valid(self):
  out=collect({'sources':[HBO]},{'items':[dict(title='Gone',sourceId=HBO['id'],dateKind='exact',date=day(3).isoformat())]},api=getter([page([])]),key='k')
  self.assertEqual(out['sources'][0]['status'],'ok');self.assertEqual(out['items'],[])
 def test_collect_ok_note_and_credit(self):
  out=collect({'sources':[HBO]},{},api=getter([page([change('1',2)])]),key='k',fetch=lambda u:self.fail('no html'),check=lambda u:self.fail('no robots'))
  n=out['sources'][0]['note'];self.assertEqual(out['sources'][0]['status'],'ok');self.assertIn('API quota used 15 of 1000',n);self.assertIn('Movie of the Night',n);self.assertEqual(len(out['items']),1)
 def test_api_error_preserves_prior_and_hides_key(self):
  old,_=motn.rows_for(HBO,now(),'k',get=getter([page([change('1',2)])]),pause=0)
  def boom(p,k):raise ValueError('API error HTTP 429')
  out=collect({'sources':[HBO]},{'items':old},api=boom,key='SECRETKEY')
  self.assertEqual(out['sources'][0]['status'],'error');self.assertEqual(out['items'],old);self.assertNotIn('SECRETKEY',str(out))
 def test_missing_key_in_collect_is_an_error(self):
  out=collect({'sources':[HBO]},{},api=lambda p,k:self.fail('must not call'),key='')
  self.assertEqual(out['sources'][0]['status'],'error');self.assertIn('MOTN_API_KEY',out['sources'][0]['note'])
 def test_disabled_never_calls_api(self):
  out=collect({'sources':[dict(HBO,enabled=False)]},{},api=lambda p,k:self.fail('must not call'),key='k')
  self.assertEqual(out['sources'][0]['status'],'unverified')
 def test_min_interval_skips_api(self):
  recent=(dt.datetime.now(dt.timezone.utc)-dt.timedelta(hours=5)).isoformat();prior=dict(id=HBO['id'],name='n',url=HBO['url'],status='ok',checkedAt=recent,note='x')
  out=collect({'sources':[HBO]},{'items':[],'sources':[prior]},api=lambda p,k:self.fail('must not call'),key='k');self.assertEqual(out['sources'][0],prior)
 def test_api_url_guard_and_key_header(self):
  import urllib.request
  seen={}
  class R:
   headers={'X-Quota-Used':'3'}
   def read(self,n):return b'{"changes":[],"shows":{},"hasMore":false}'
   def __enter__(self):return self
   def __exit__(self,*a):return False
  class O:
   def open(self,req,timeout=0):seen['url']=req.full_url;seen['key']=req.get_header('X-api-key');return R()
  orig=urllib.request.build_opener;urllib.request.build_opener=lambda *a:O()
  try:data,heads=motn.api_get({'country':'au','catalogs':'hbo.subscription','cursor':'a&b?c'},'KEY')
  finally:urllib.request.build_opener=orig
  self.assertTrue(seen['url'].startswith('https://api.movieofthenight.com/v4/changes?'));self.assertIn('cursor=a%26b%3Fc',seen['url']);self.assertEqual(seen['key'],'KEY');self.assertEqual(heads['x-quota-used'],'3')
if __name__=='__main__':unittest.main()
