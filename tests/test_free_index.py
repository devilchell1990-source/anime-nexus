import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'plugin.video.animenexus'))
from resources.lib.free_index import *

def row(title,slug,duration=1440,relation='allow',countries='GB US',vid='abc123DEF_-',player=None):
    from xml.sax.saxutils import escape
    loc=player or 'https://www.youtube.com/embed/'+vid
    return f'''<url><loc>https://anime.ad/videos/{slug}/episode</loc><video:video>
      <video:title>{escape(title)}</video:title><video:player_loc allow_embed="yes">{loc}</video:player_loc>
      <video:duration>{duration}</video:duration><video:restriction relationship="{relation}">{countries}</video:restriction>
      </video:video></url>'''
def sitemap(*rows):
    return ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:video="http://www.google.com/schemas/sitemap-video/1.1">'+''.join(rows)+'</urlset>').encode()

class FreeIndexTests(unittest.TestCase):
    def setUp(self):
        self.media={'title':{'english':'Example Galaxy','romaji':'Ginga Test'},'format':'TV','duration':24,'synonyms':[]}

    def test_parse_and_match_region(self):
        records=parse_sitemap(sitemap(
            row('Example Galaxy EP04 English Dub','example-galaxy-english-dub-full-episodes'),
            row('Example Galaxy EP04 English Sub','example-galaxy-english-sub-full-episodes',countries='US',vid='abc123DEF_0'),
            row('Example Galaxy EP05 English Sub','example-galaxy-english-sub-full-episodes',vid='abc123DEF_1')))
        self.assertEqual([r['video'] for r in match_rows(records,self.media,4,'GB')],['abc123DEF_-'])

    def test_ignore_suffix_and_wrong_sequel(self):
        records=parse_sitemap(sitemap(
            row('Example Galaxy Episode 4','example-galaxy-hd-remaster',vid='abc123DEF_1'),
            row('Example Galaxy Revenge Episode 4','example-galaxy-revenge',vid='abc123DEF_2'),
            row('Example Galaxy Episode 4','full-anime-episodes',vid='abc123DEF_3')))
        self.assertEqual([r['video'] for r in match_rows(records,self.media,4,'GB')],['abc123DEF_1','abc123DEF_3'])

    def test_skip_promo_invalid_url_and_long_compilation(self):
        records=parse_sitemap(sitemap(
            row('Example Galaxy EP04 - Trailer','example-galaxy',vid='abc123DEF_0'),
            row('Example Galaxy EP04','example-galaxy',player='https://example.org/embed/abc123DEF_1'),
            row('Example Galaxy EP04','example-galaxy',duration=7200,vid='abc123DEF_2'),
            row('Example Galaxy EP04','example-galaxy',vid='abc123DEF_3')))
        self.assertEqual([r['video'] for r in match_rows(records,self.media,4,'GB')],['abc123DEF_3'])

    def test_no_invented_episode(self):
        records=parse_sitemap(sitemap(row('Episode subtitle only','example-galaxy')))
        self.assertEqual(match_rows(records,self.media,1,'GB'),[])
    
    def test_do_not_confuse_seasons(self):
        records=parse_sitemap(sitemap(row('Example Galaxy EP04','example-galaxy-season-2-english-dub')))
        self.assertEqual(match_rows(records,self.media,4,'GB'),[])
    def test_deny_list(self):
        records=parse_sitemap(sitemap(
            row('Example Galaxy EP04','example-galaxy',relation='deny',countries='GB'),
            row('Example Galaxy EP04','example-galaxy',relation='deny',countries='US',vid='abc123DEF_1')))
        self.assertEqual([r['video'] for r in match_rows(records,self.media,4,'GB')],['abc123DEF_1'])

    def test_invalid_sitemap(self):
        with self.assertRaises(ApiError):parse_sitemap(b'<not-xml')

if __name__=='__main__':unittest.main()
