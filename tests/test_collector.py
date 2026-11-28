import unittest
from collect import collect,parse,now
S=dict(id='test',name='Test only',url='https://leaving-soon.sree.io/',country='AU',service='Prime Video',enabled=True,reviewed_reuse=True,verified_parser=True,root_selector='main',heading_pattern=r'Leaves Prime Video in \d+ days?',title_selector='[data-title]')
HTML='<main><h5>Leaves Prime Video in 3 days</h5><ul><li><span data-title="Fixture Title">Fixture Title</span></li></ul></main>'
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
if __name__=='__main__':unittest.main()
