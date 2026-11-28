import unittest,datetime as dt
from zoneinfo import ZoneInfo
from collect import collect,parse,now
def today():return dt.datetime.now(ZoneInfo('Australia/Sydney')).date()
def day(n):return (today()+dt.timedelta(days=n)).isoformat()
NFX=dict(id='nfx',name='Netflix test',url='https://isitonnetflix.com/leaving-netflix/',country='AU',service='Netflix',scope='Australia rows only, filtered from a multi-country page',enabled=True,reviewed_reuse=True,verified_parser=True,
 row_selector='a.lrow',country_selector='.lcountry',country_name='Australia',title_selector='.lt',date_selector='.ldate',type_selector='.lm',status_selector='.lstatus',credit='Test credit')
def row(title,kind,country,date,status='2 days left',flag='\U0001F1E6\U0001F1FA',attr=' data-astro-cid-x=""'):
 return ('<a class="lrow"'+attr+' href="/?q=x"><span class="ltitle"><span class="lt">'+title+'</span><span class="lm">'+kind+'</span></span>'
  '<span class="lcountry"><span class="lf">'+flag+'</span>'+country+'</span><span class="ldate num a">'+date+'</span><span class="lstatus">'+status+'</span></a>')
def filler(n=10):return ''.join(row('Filler '+str(i),'Movie','United Kingdom',day(3),flag='UK') for i in range(n))
def page(*rows,fill=True):return '<body><h1>Leaving Netflix</h1><p>updated daily</p><div class="list-grid"><div class="ltable">'+''.join(rows)+(filler() if fill else '')+'</div></div></body>'
AU=lambda:[row('Fixture Series','Series','Australia',day(1),'1 day left'),row('Fixture Movie','Movie','Australia',day(2)),row('Fixture Odd','Special','Australia',day(5),'')]
class Tests(unittest.TestCase):
 def test_only_australian_rows_exact_dates(self):
  rows=parse(page(*AU(),row('UK Only','Movie','United Kingdom',day(1)),row('Austria Only','Movie','Austria',day(1))),NFX,now());by={r['title']:r for r in rows}
  self.assertEqual(sorted(by),['Fixture Movie','Fixture Odd','Fixture Series'])
  a=by['Fixture Series'];self.assertEqual((a['type'],a['dateKind'],a['date'],a['service']),('tv','exact',day(1),'Netflix'));self.assertIn('Last day '+day(1),a['reportedText']);self.assertIn('1 day left',a['reportedText'])
  self.assertEqual(by['Fixture Movie']['type'],'movie');self.assertEqual(by['Fixture Odd']['type'],'unknown');self.assertNotIn('days left',by['Fixture Odd']['reportedText'])
  self.assertNotIn('relativeDays',a);self.assertNotIn('serviceUrl',a)
 def test_real_markup_shape(self):
  real='<a class="lrow" data-astro-cid-5olo5rxm="" href="/?q=Fixture%20Title"><span class="ltitle" data-astro-cid-5olo5rxm=""><span class="lt" data-astro-cid-5olo5rxm="">Fixture Title</span><span class="lm" data-astro-cid-5olo5rxm="">Series</span></span><span class="lcountry" data-astro-cid-5olo5rxm=""><span class="lf" data-astro-cid-5olo5rxm="">\U0001F1E6\U0001F1FA</span>Australia</span><span class="ldate num a" data-astro-cid-5olo5rxm="">'+day(1)+'</span><span class="lstatus" data-astro-cid-5olo5rxm="">1 day left</span></a>'
  rows=parse(page(real),NFX,now());self.assertEqual([(r['title'],r['type'],r['date']) for r in rows],[('Fixture Title','tv',day(1))])
 def test_duplicates_collapsed(self):
  self.assertEqual(len(parse(page(*AU(),*AU()),NFX,now())),3)
 def test_no_australian_rows_is_valid_empty(self):
  self.assertEqual(parse(page(),NFX,now()),[])
  out=collect({'sources':[NFX]},{'items':[dict(title='Gone',sourceId='nfx',dateKind='exact',date=day(3))]},fetch=lambda u:page(),check=lambda u:None)
  self.assertEqual(out['sources'][0]['status'],'ok');self.assertEqual(out['items'],[])
 def test_too_few_rows_refused(self):
  with self.assertRaises(ValueError):parse(page(*AU(),fill=False),NFX,now())
 def test_layout_change_refused(self):
  with self.assertRaises(ValueError):parse(page(*AU()).replace('class="ldate','class="dd'),NFX,now())
 def test_bad_date_refused(self):
  with self.assertRaises(ValueError):parse(page(row('Bad','Movie','Australia','soon')),NFX,now())
  with self.assertRaises(ValueError):parse(page(row('Bad','Movie','Australia','2026-13-45')),NFX,now())
  with self.assertRaises(ValueError):parse(page(row('Far','Movie','Australia','2099-01-01')),NFX,now())
 def test_layout_change_preserves_prior(self):
  old=parse(page(*AU()),NFX,now())
  out=collect({'sources':[NFX]},{'items':old},fetch=lambda u:page(*AU()).replace('class="lrow"','class="r"'),check=lambda u:None)
  self.assertEqual(out['sources'][0]['status'],'error');self.assertEqual(out['items'],old)
 def test_credit_and_status_note(self):
  out=collect({'sources':[NFX]},{},fetch=lambda u:page(*AU()),check=lambda u:None)
  self.assertEqual(out['sources'][0]['status'],'ok');self.assertEqual(len(out['items']),3);self.assertIn('Credit: Test credit',out['sources'][0]['note'])
 def test_expired_rows_dropped(self):
  out=collect({'sources':[NFX]},{},fetch=lambda u:page(row('Old','Movie','Australia',day(-2)),row('New','Movie','Australia',day(2))),check=lambda u:None)
  self.assertEqual([r['title'] for r in out['items']],['New'])
 def test_min_interval_skips_fetch_and_keeps_rows(self):
  cfg=dict(NFX,min_interval_hours=20);old=parse(page(*AU()),cfg,now())
  recent=(dt.datetime.now(dt.timezone.utc)-dt.timedelta(hours=12)).isoformat()
  prior=dict(id='nfx',name='n',url=cfg['url'],status='ok',checkedAt=recent,note='3 public reports')
  out=collect({'sources':[cfg]},{'items':old,'sources':[prior]},fetch=lambda u:self.fail('must not fetch'),check=lambda u:self.fail('must not check'))
  self.assertEqual(out['sources'][0],prior);self.assertEqual(len(out['items']),3)
 def test_min_interval_expired_fetches(self):
  cfg=dict(NFX,min_interval_hours=20);seen=[]
  old_stamp=(dt.datetime.now(dt.timezone.utc)-dt.timedelta(hours=24)).isoformat()
  prior=dict(id='nfx',name='n',url=cfg['url'],status='ok',checkedAt=old_stamp,note='x')
  out=collect({'sources':[cfg]},{'items':[],'sources':[prior]},fetch=lambda u:seen.append(u) or page(*AU()),check=lambda u:None)
  self.assertEqual(len(seen),1);self.assertEqual(len(out['items']),3)
 def test_min_interval_not_applied_after_error(self):
  cfg=dict(NFX,min_interval_hours=20);seen=[]
  prior=dict(id='nfx',name='n',url=cfg['url'],status='error',checkedAt=now(),note='x')
  collect({'sources':[cfg]},{'items':[],'sources':[prior]},fetch=lambda u:seen.append(u) or page(*AU()),check=lambda u:None);self.assertEqual(len(seen),1)
 def test_disabled_netflix_never_fetches(self):
  out=collect({'sources':[dict(NFX,enabled=False)]},{},fetch=lambda u:self.fail('must not fetch'),check=lambda u:self.fail('must not check'))
  self.assertEqual(out['sources'][0]['status'],'unverified');self.assertEqual(out['items'],[])
 def test_host_allowlist(self):
  from collect import read
  for bad in ['https://isitonnetflix.com/leaving-netflix/?country=AU','http://isitonnetflix.com/','https://evil.example/']:
   with self.assertRaises(ValueError):read(bad)
if __name__=='__main__':unittest.main()
