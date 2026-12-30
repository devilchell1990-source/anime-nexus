import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'plugin.video.animenexus'))
from resources.lib.core import *

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store=Store(str(Path(self.tmp.name)/'db.sqlite'))
        self.media={'id':42,'title':{'english':'Example Galaxy','romaji':'Ginga Test','native':None},
            'format':'TV','status':'RELEASING','duration':24,'episodes':12,
            'nextAiringEpisode':{'episode':5},'synonyms':['Galaxy Example']}

    def test_title(self):
        self.assertEqual(title(self.media),'Example Galaxy')
        self.assertEqual(title(self.media,False),'Ginga Test')

    def test_release_count(self):
        self.assertEqual(released_count(self.media),4)
        self.assertEqual(released_count({'format':'TV','status':'NOT_YET_RELEASED','episodes':24}),0)

    def test_matching(self):
        for text,ep,good in [
            ('Example Galaxy - Episode 04 [English Sub]',4,True),
            ('Ginga Test | EP.04',4,True),
            ('Galaxy Example - 04v2',4,False),
            ('Example Galaxy - Episode 14',4,False),
            ('Example Galaxy Episode 04 Trailer',4,False),
            ('Example Galaxy Episode 04-05',4,False),
            ('Unrelated Galaxy Episode 04',4,False)]:
            self.assertEqual(matches(self.media,text,ep),good,text)

    def test_youtube_url(self):
        self.assertEqual(youtube_id('https://www.youtube.com/watch?v=abc123DEF_-'),'abc123DEF_-')
        self.assertEqual(youtube_id('https://youtu.be/abc123DEF_-'),'abc123DEF_-')
        self.assertIsNone(youtube_id('https://youtube.com.example.org/watch?v=abc123DEF_-'))
        self.assertIsNone(youtube_id('https://user@youtube.com/watch?v=abc123DEF_-'))
        self.assertEqual(youtube_route('abc123DEF_-'),'plugin://plugin.video.youtube/play/?video_id=abc123DEF_-')

    def test_streams(self):
        self.media['streamingEpisodes']=[
            {'title':'Episode 4','url':'https://youtu.be/abc123DEF_-','site':'YouTube'},
            {'title':'Episode 14','url':'https://example.org/14','site':'Other'},
            {'title':'Episode 4','url':'javascript:alert(1)'}]
        self.assertEqual(len(streaming_links(self.media,4)),1)

    def test_watchlist_and_toggle(self):
        self.store.add(self.media)
        self.assertEqual(self.store.lists()[0]['id'],42)
        self.assertTrue(self.store.toggle(42,1))
        self.assertEqual(self.store.watched(42),{1})
        self.assertFalse(self.store.toggle(42,1))
        self.store.remove(42)
        self.assertEqual(self.store.lists(),[])

    def test_cache(self):
        self.assertEqual(self.store.cached('x',60,lambda:42),42)
        self.assertEqual(self.store.cached('x',60,lambda:43),42)
        self.store.clear()
        self.assertEqual(self.store.cached('x',60,lambda:43),43)

    def test_catalog_payload(self):
        with patch('resources.lib.core.fetch',return_value=b'{"data":{"Page":{"media":[],"pageInfo":{"hasNextPage":false}}}}') as f:
            self.assertEqual(Catalog(self.store).page('search',2,'Example')['media'],[])
            payload=f.call_args.args[1]
            self.assertEqual(payload['variables'],{'page':2,'term':'Example'})
            self.assertIn('isAdult:false',payload['query'])

    def test_region_filter_and_duration(self):
        provider=PublisherSearch(self.store,'TESTKEY','GB')
        provider.channels=[CHANNELS[0]]
        snippets={'items':[
            {'id':{'videoId':'abc123DEF_-'},'snippet':{'channelId':CHANNELS[0][1],'title':'Example Galaxy Episode 4'}},
            {'id':{'videoId':'abc123DEF_0'},'snippet':{'channelId':CHANNELS[0][1],'title':'Example Galaxy Episode 4'}},
            {'id':{'videoId':'abc123DEF_1'},'snippet':{'channelId':CHANNELS[0][1],'title':'Example Galaxy Episode 4'}}]}
        videos={'items':[
            {'id':'abc123DEF_-','status':{'privacyStatus':'public','embeddable':True},'contentDetails':{'duration':'PT24M'}},
            {'id':'abc123DEF_0','status':{'privacyStatus':'public','embeddable':True},'contentDetails':{'duration':'PT24M','regionRestriction':{'blocked':['GB']}}},
            {'id':'abc123DEF_1','status':{'privacyStatus':'public','embeddable':True},'contentDetails':{'duration':'PT2M'}}]}
        with patch.object(provider,'api',side_effect=[snippets,videos]):
            self.assertEqual([v['video'] for v in provider.search(self.media,4)],['abc123DEF_-'])

    def test_community_catalogue(self):
        catalog=CommunityCatalog(self.store,'https://example.org/catalogue.json')
        data={'name':'Test catalogue','entries':[
          {'anilist_id':42,'episode':4,'url':'https://example.org/open.mp4','rights':'CC BY 4.0','title':'Episode 4'},
          {'anilist_id':42,'episode':4,'url':'https://example.org/watch','rights':'CC BY 4.0'},
          {'anilist_id':42,'episode':4,'url':'https://example.org/no-rights.mp4'},
          {'anilist_id':42,'episode':5,'url':'https://example.org/open5.m3u8','rights':'Publisher permission'}]}
        with patch('resources.lib.core.fetch',return_value=json.dumps(data).encode()):
            self.assertEqual(len(catalog.items()),2)
            self.assertEqual(catalog.search(42,4)[0]['rights'],'CC BY 4.0')
    def test_duration(self):
        self.assertEqual(duration_seconds('PT1H22M3S'),4923)
        self.assertEqual(duration_seconds('invalid'),0)

if __name__=='__main__':unittest.main()
