import unittest
from collect import collect,parse,now
S=dict(id='test',name='Test only',url='https://leaving-soon.sree.io/',country='AU',service='Prime Video',enabled=True,reviewed_reuse=True,verified_parser=True,root_selector='main',heading_pattern=r'Leaves Prime Video in \d+ days?',title_selector='[data-title]')
HTML='<main><h5>Leaves Prime Video in 3 days</h5><ul><li><span data-title="Fixture Title">Fixture Title</span></li></ul></main>'
import datetime as dt
LIVE=dict(S,id='live',root_selector='body',heading_pattern=r'Leaves Prime Video in (?:\d+ days?|some days?)',unknown_heading_pattern=r'Leaving Some Days?\b',item_id_pattern=r'(movie|tv)_\d+',title_selector='a',scope='Australia, per source page')
def page(stamp):
 return ('<body><nav><ul><li>Home</li></ul></nav><p>Updated '+stamp+'</p>'
  '<h5>Leaves Prime Video in 1 day</h5><div class="block"><ul class="is-unstyled">'
  '<li id="movie_1" class="x"><span><a href="https://www.primevideo.com/detail/ABC123/?jic=8&ref_=x">Fixture &amp; Film</a></span></li>'
  '<li id="tv_2"><span><a href="https://evil.example/detail/ABC">Fixture Show</a></span></li></ul></div>'
  '<h5>Leaves Prime Video in 12 days</h5><ul><li id="movie_3"><span><a>Third</a></span></li><li id="movie_1"><span><a>Duplicate</a></span></li></ul>'
  '<h5>Leaving Some Days 5</h5><ul><li id="tv_9"><span><a>Undated</a></span></li></ul>'
  '<h5>Other heading</h5><ul><li id="movie_77"><span><a>Not under a leaving heading</a></span></li></ul></body>')
def fresh():return (dt.datetime.now(dt.timezone.utc)-dt.timedelta(hours=2)).strftime('%Y-%m-%dT%H:%M:%S+00:00')
class Tests(unittest.TestCase):
 def test_relative_not_invented(self):
  row=parse(HTML,S,now())[0];self.assertIsNone(row['date']);self.assertEqual(row['type'],'unknown');self.assertEqual(row['dateKind'],'relative')
 def test_selector_failure(self):
  with self.assertRaises(ValueError):parse(HTML.replace('data-title','data-wrong'),S,now())
 def test_disabled_never_fetches(self):
  out=collect({'sources':[dict(S,enabled=False)]},{},fetch=lambda u:self.fail('must not fetch'),check=lambda u:self.fail('must not check'))
  self.assertEqual(out['sources'][0]['status'],'unverified');self.assertEqual(out['items'],[])
 def test_review_required(self):
  out=collect({'sources':[dict(S,reviewed_reuse=False)]},{},fetch=lambda u:self.fail('must not fetch'))
  self.assertEqual(out['items'],[])
 def test_success(self):
  out=collect({'sources':[S]},{},fetch=lambda u:HTML,check=lambda u:None)
  self.assertEqual(len(out['items']),1);self.assertEqual(out['sources'][0]['status'],'ok')
 def test_error_preserves_prior(self):
  old=parse(HTML,S,now())
  def fail(u):raise RuntimeError('blocked')
  out=collect({'sources':[S]},{'items':old},fetch=fail,check=lambda u:None)
  self.assertEqual(out['items'],old);self.assertEqual(out['sources'][0]['status'],'error')
 def test_robots_block_preserves_prior(self):
  old=parse(HTML,S,now())
  def fail(u):raise ValueError('robots disallow')
  out=collect({'sources':[S]},{'items':old},fetch=lambda u:self.fail('must not fetch'),check=fail)
  self.assertEqual(out['items'],old);self.assertEqual(out['sources'][0]['status'],'error')
 def test_wrong_region(self):
  out=collect({'sources':[dict(S,country='US')]},{},fetch=lambda u:self.fail('must not fetch'))
  self.assertEqual(out['items'],[]);self.assertEqual(out['sources'][0]['status'],'error')
 def test_live_layout(self):
  rows=parse(page(fresh()),LIVE,now());by={r['title']:r for r in rows}
  self.assertEqual(sorted(by),['Fixture & Film','Fixture Show','Third','Undated'])
  a=by['Fixture & Film'];self.assertEqual((a['type'],a['dateKind'],a['relativeDays'],a['date']),('movie','relative',1,None))
  self.assertEqual(a['serviceUrl'],'https://www.primevideo.com/detail/ABC123/')
  self.assertEqual(by['Fixture Show']['type'],'tv');self.assertNotIn('serviceUrl',by['Fixture Show'])
  self.assertEqual(by['Third']['relativeDays'],12);self.assertNotIn('serviceUrl',by['Third'])
  u=by['Undated'];self.assertEqual((u['dateKind'],u['type']),('unknown','tv'));self.assertNotIn('relativeDays',u)
 def test_live_collect_notes_page_time(self):
  out=collect({'sources':[LIVE]},{},fetch=lambda u:page(fresh()),check=lambda u:None)
  self.assertEqual(out['sources'][0]['status'],'ok');self.assertIn('Source page updated',out['sources'][0]['note']);self.assertEqual(len(out['items']),4)
 def test_stale_source_page_rejected(self):
  old=parse(page(fresh()),LIVE,now());stale=(dt.datetime.now(dt.timezone.utc)-dt.timedelta(hours=60)).strftime('%Y-%m-%dT%H:%M:%S+00:00')
  out=collect({'sources':[LIVE]},{'items':old},fetch=lambda u:page(stale),check=lambda u:None)
  self.assertEqual(out['sources'][0]['status'],'error');self.assertEqual(out['items'],old)
 def test_structure_change_preserves_prior(self):
  old=parse(page(fresh()),LIVE,now())
  out=collect({'sources':[LIVE]},{'items':old},fetch=lambda u:'<body><h5>Leaves Prime Video in 1 day</h5><ul><li id="movie_1">No link</li></ul></body>',check=lambda u:None)
  self.assertEqual(out['sources'][0]['status'],'error');self.assertEqual(out['items'],old)
 def test_empty_page_refused(self):
  out=collect({'sources':[LIVE]},{},fetch=lambda u:'<body><p>Maintenance</p></body>',check=lambda u:None)
  self.assertEqual(out['sources'][0]['status'],'error');self.assertEqual(out['items'],[])
 def test_mass_drop_refused(self):
  old=[dict(title='T'+str(i),sourceId='live',dateKind='relative') for i in range(20)]
  out=collect({'sources':[LIVE]},{'items':old},fetch=lambda u:page(fresh()),check=lambda u:None)
  self.assertEqual(out['sources'][0]['status'],'error');self.assertEqual(len(out['items']),20)
if __name__=='__main__':unittest.main()
