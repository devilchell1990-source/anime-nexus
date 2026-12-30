"""Pure Python catalogue, matching and online-source helpers."""
import hashlib
import html
import json
import re
import sqlite3
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

ANILIST = 'https://graphql.anilist.co'
YOUTUBE = 'https://www.googleapis.com/youtube/v3/'
FIELDS = '''id title { romaji english native } synonyms format status episodes
duration season seasonYear averageScore genres description(asHtml:false)
coverImage { large extraLarge } bannerImage
nextAiringEpisode { episode airingAt }
startDate { year month day }
'''
DETAIL = FIELDS + '''streamingEpisodes { title thumbnail url site }
externalLinks { site url type }
relations { edges { relationType node { id type title { romaji english native } coverImage { large } format } } }'''
CHANNELS = [
    ('GUNDAM Channel INTL', 'UCejtUitnpnf8Be-v5NuDSLw', False),
    ('Anime! on TMS', 'UCzGf0DdUJVrsbcWL3e_tK1Q', False),
    ('Muse Asia', 'UCGbshtvS9t-8CW11W7TooQg', True),
    ('Ani-One Asia', 'UC0wNSTMWIL3qaorLx0jie6A', True),
]
PLAYLISTS = [
    ('Mobile Suit Gundam Unicorn RE:0096 (official playlist)', 'PLAKqAsKfNksU'),
    ('God Mars - official English subtitles', 'PLj2Ugc-vxcWGDWFMIlD5i-gz3u2s4tMa-'),
    ('We Rent Tsukumogami - official English subtitles', 'PLj2Ugc-vxcWHnPJDXLZMmBqVm37XnI06x'),
    ('The Gutsy Frog - official English subtitles', 'PLj2Ugc-vxcWG_zTnv_Bzlo_T9tG2xDmzD')
]
GENRES = ['Action','Adventure','Comedy','Drama','Fantasy','Horror','Mystery','Psychological','Romance','Sci-Fi','Slice of Life','Sports','Supernatural','Thriller']

class ApiError(Exception):
    pass

def fetch(url, payload=None, max_bytes=8_000_000, timeout=12):
    body = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(url, data=body, headers={
        'Accept':'application/json, application/atom+xml',
        'Content-Type':'application/json', 'User-Agent':'AnimeNexus/0.1.1 (+https://github.com/devilchell1990-source/anime-nexus)'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            data = res.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise ApiError('Provider response too large.')
        return data
    except urllib.error.HTTPError as exc:
        raise ApiError('Provider returned HTTP %s.' % exc.code) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ApiError('Provider unavailable. Check your internet connection.') from None

def decode(raw):
    try:
        return json.loads(raw.decode('utf-8'))
    except (ValueError, UnicodeError):
        raise ApiError('Provider returned an invalid response.') from None

class Store:
    def __init__(self, path):
        self.path = path
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, expires INTEGER, data TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS anime (id INTEGER PRIMARY KEY, data TEXT, updated INTEGER)')
            db.execute('CREATE TABLE IF NOT EXISTS watched (id INTEGER, ep INTEGER, PRIMARY KEY (id,ep))')

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def cached(self, key, ttl, getter):
        with self.connect() as db:
            row = db.execute('SELECT expires,data FROM cache WHERE key=?',(key,)).fetchone()
        if row and row[0] >= time.time():
            return json.loads(row[1])
        try:
            data = getter()
        except ApiError:
            # Retain last-known metadata for up to 7 days after expiration.
            if row and row[0] > time.time() - 7*86400:
                return json.loads(row[1])
            raise
        with self.connect() as db:
            db.execute('INSERT OR REPLACE INTO cache VALUES (?,?,?)',(key,int(time.time())+ttl,json.dumps(data,ensure_ascii=False)))
        return data

    def clear(self):
        with self.connect() as db:
            db.execute('DELETE FROM cache')

    def lists(self):
        with self.connect() as db:
            return [json.loads(r[0]) for r in db.execute('SELECT data FROM anime ORDER BY updated DESC')]

    def add(self, media):
        with self.connect() as db:
            db.execute('INSERT OR REPLACE INTO anime VALUES (?,?,?)',(media['id'],json.dumps(media,ensure_ascii=False),int(time.time())))

    def remove(self, aid):
        with self.connect() as db:
            db.execute('DELETE FROM anime WHERE id=?',(aid,))

    def watched(self, aid):
        with self.connect() as db:
            return {r[0] for r in db.execute('SELECT ep FROM watched WHERE id=?',(aid,))}

    def toggle(self, aid, ep):
        with self.connect() as db:
            found = db.execute('SELECT 1 FROM watched WHERE id=? AND ep=?',(aid,ep)).fetchone()
            if found:
                db.execute('DELETE FROM watched WHERE id=? AND ep=?',(aid,ep))
            else:
                db.execute('INSERT INTO watched VALUES (?,?)',(aid,ep))
            return not found

class Catalog:
    def __init__(self, store):
        self.store = store

    def query(self, query, vars, ttl=1800):
        payload = {'query':query,'variables':vars}
        key = 'anilist:' + hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
        def load():
            result = decode(fetch(ANILIST,payload))
            if result.get('errors') or not result.get('data'):
                raise ApiError('AniList could not complete this request.')
            return result['data']
        return self.store.cached(key,ttl,load)

    def page(self, kind, page=1, term=''):
        args = {
            'trending':'sort:TRENDING_DESC', 'popular':'sort:POPULARITY_DESC',
            'top':'sort:SCORE_DESC', 'airing':'status:RELEASING,sort:TRENDING_DESC',
            'upcoming':'status:NOT_YET_RELEASED,sort:POPULARITY_DESC',
            'movies':'format:MOVIE,sort:POPULARITY_DESC',
            'ova':'format_in:[OVA,ONA,SPECIAL],sort:POPULARITY_DESC',
            'search':'search:$term,sort:SEARCH_MATCH', 'genre':'genre:$term,sort:POPULARITY_DESC'
        }
        mode = args[kind]
        sig = '$page:Int' + (',$term:String' if kind in ('search','genre') else '')
        variables = {'page':page}
        if kind in ('search','genre'):
            variables['term'] = term
        q = 'query('+sig+'){Page(page:$page,perPage:25){pageInfo{hasNextPage} media(type:ANIME,isAdult:false,'+mode+'){'+FIELDS+'}}}'
        return self.query(q,variables)['Page']

    def detail(self, aid):
        q = 'query($id:Int){Media(id:$id,type:ANIME){'+DETAIL+'}}'
        return self.query(q,{'id':aid},3600)['Media']

def title(m, english=True):
    titles = m.get('title') or {}
    return (titles.get('english') if english else titles.get('romaji')) or titles.get('romaji') or titles.get('english') or titles.get('native') or 'Untitled'

def normal(s):
    s=unicodedata.normalize('NFKC',html.unescape(s or '')).casefold()
    return ' '.join(re.findall(r'[^\W_]+',s,flags=re.UNICODE))

def aliases(media):
    return {normal(t) for t in list((media.get('title') or {}).values()) + (media.get('synonyms') or []) if isinstance(t,str) and len(normal(t))>=3}

def episode_number(s):
    # Reject clips, teasers or ambiguous ranges; recognize episode/ep, E01, and " - 01".
    if re.search(r'\b(?:trailer|preview|teaser|opening|ending|recap|clip|shorts)\b', s, re.I):
        return None
    if re.search(r'\d\s*[-~–]\s*\d', s):
        return None
    for p in (r'\b(?:episode|ep)[.\s_-]*(\d{1,4})(?!\d)',r'\bE(\d{1,4})(?!\d)',r'\s[-–]\s(\d{1,4})(?=\b)'):
        m=re.search(p,s,re.I)
        if m:return int(m.group(1))
    return None

def matches(media, text, ep):
    cleaned=normal(text)
    if not any(' '+a+' ' in ' '+cleaned+' ' for a in aliases(media)):
        return False
    if media.get('format')=='MOVIE':
        return bool(re.search(r'\b(?:full movie|full film|full anime movie)\b',text,re.I))
    return episode_number(text)==ep

def released_count(media):
    if media.get('status')=='NOT_YET_RELEASED':
        return 0
    if media.get('nextAiringEpisode'):
        return max(0,int(media['nextAiringEpisode']['episode'])-1)
    if media.get('format')=='MOVIE':
        return 1
    known = media.get('episodes')
    # Unknown number: use episode entries, not an invented count.
    nums = [episode_number(e.get('title','')) for e in media.get('streamingEpisodes') or []]
    return int(known or max([n for n in nums if n is not None] or [0]))

def youtube_id(url):
    try:
        u=urllib.parse.urlsplit(url)
        if u.scheme!='https' or u.username or u.password:
            return None
        if u.hostname in ('youtube.com','www.youtube.com','m.youtube.com'):
            vid=urllib.parse.parse_qs(u.query).get('v',[''])[0] if u.path=='/watch' else ''
        elif u.hostname=='youtu.be':
            vid=u.path.strip('/')
        else:
            return None
        return vid if re.fullmatch(r'[\w-]{11}',vid,flags=re.ASCII) else None
    except ValueError:
        return None

def web_url(url):
    try:
        u=urllib.parse.urlsplit(url)
        return bool(u.scheme=='https' and u.hostname and not u.username and not u.password)
    except ValueError:
        return False

def youtube_route(vid):
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}',vid):
        raise ApiError('Invalid YouTube video ID.')
    return 'plugin://plugin.video.youtube/play/?video_id='+vid

def streaming_links(media, ep):
    out=[]
    for e in media.get('streamingEpisodes') or []:
        url=e.get('url') or ''
        if not web_url(url):
            continue
        if media.get('format')=='MOVIE' or episode_number(e.get('title',''))==ep:
            out.append(dict(name=e.get('site') or 'Official episode',title=e.get('title') or '',url=url,thumb=e.get('thumbnail') or '',video=youtube_id(url)))
    return out

def duration_seconds(value):
    m=re.fullmatch(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?',value or '')
    if not m:return 0
    h,mn,s=(int(x or 0) for x in m.groups())
    return h*3600+mn*60+s

class PublisherSearch:
    def __init__(self, store, key, region='GB', asia=False):
        self.store=store
        self.key=key
        self.region=region if re.fullmatch(r'[A-Z]{2}',region) else 'GB'
        self.channels=[c for c in CHANNELS if asia or not c[2]]

    def api(self, route, params, ttl=21600):
        if not self.key:
            raise ApiError('Set an optional YouTube Data API key in Settings.')
        params=dict(params, key=self.key)
        safe_key='yt:'+hashlib.sha256((route+json.dumps(params,sort_keys=True)).encode()).hexdigest()
        def load():
            data=decode(fetch(YOUTUBE+route+'?'+urllib.parse.urlencode(params)))
            if 'error' in data:raise ApiError('YouTube API request failed.')
            return data
        return self.store.cached(safe_key,ttl,load)

    def search(self, media, ep):
        q=title(media)
        candidates={}
        for name,cid,_ in self.channels:
            r=self.api('search',{'part':'snippet','type':'video','channelId':cid,'q':q,
                'regionCode':self.region,'maxResults':25,'videoEmbeddable':'true',
                'videoSyndicated':'true'})
            for item in r.get('items',[]):
                s=item.get('snippet',{})
                vid=(item.get('id') or {}).get('videoId','')
                text=html.unescape(s.get('title',''))
                if s.get('channelId')==cid and re.fullmatch(r'[A-Za-z0-9_-]{11}',vid) and matches(media,text,ep):
                    candidates[vid]={'title':text,'name':name,'video':vid,'thumb':(s.get('thumbnails',{}).get('high') or {}).get('url','')}
        if not candidates:return []
        ids=list(candidates)
        result=[]
        for i in range(0,len(ids),50):
            r=self.api('videos',{'part':'contentDetails,status,snippet','id':','.join(ids[i:i+50])})
            for item in r.get('items',[]):
                vid=item.get('id')
                if vid not in candidates:continue
                details=item.get('contentDetails',{})
                status=item.get('status',{})
                rr=details.get('regionRestriction',{})
                if self.region in rr.get('blocked',[]) or ('allowed' in rr and self.region not in rr['allowed']):
                    continue
                expected=int(media.get('duration') or (60 if media.get('format')=='MOVIE' else 23))
                if status.get('privacyStatus')!='public' or status.get('embeddable') is not True or duration_seconds(details.get('duration',''))<max(240,expected*60*0.65):
                    continue
                result.append(candidates[vid])
        return result

    def search_recent(self,media,ep):
        from concurrent.futures import ThreadPoolExecutor
        def one(channel):
            name,cid,_=channel
            try:
                return [dict(v,name=name) for v in self.latest(cid)
                    if matches(media,v['title'],ep) and
                    re.search(r'\b(?:full episode|full movie|english (?:dub|sub)|w/subtitles)\b',v['title'],re.I)]
            except ApiError:
                return []
        with ThreadPoolExecutor(max_workers=4) as pool:
            return [item for batch in pool.map(one,self.channels) for item in batch]

    def latest(self,cid):
        import xml.etree.ElementTree as ET
        if cid not in {c[1] for c in self.channels}:
            raise ApiError('Unknown publisher.')
        def load():
            raw=fetch('https://www.youtube.com/feeds/videos.xml?'+urllib.parse.urlencode({'channel_id':cid}))
            root=ET.fromstring(raw)
            n={'a':'http://www.w3.org/2005/Atom','yt':'http://www.youtube.com/xml/schemas/2015','m':'http://search.yahoo.com/mrss/'}
            results=[]
            for item in root.findall('a:entry',n):
                vid=item.findtext('yt:videoId','',n)
                if not re.fullmatch(r'[A-Za-z0-9_-]{11}',vid):continue
                t=item.findtext('a:title','',n)
                img=item.find('m:group/m:thumbnail',n)
                results.append({'title':t,'video':vid,'thumb':img.get('url','') if img is not None else ''})
            return results
        try:
            return self.store.cached('feed:'+cid,1800,load)
        except ET.ParseError:
            raise ApiError('Publisher feed is unavailable.') from None

class CommunityCatalog:
    """User-configured, permissioned online catalogue; no scraping or link extraction.
    Expected JSON: {"name":"...", "entries":[{"anilist_id":123,"episode":1,
       "title":"...", "url":"https://.../episode.mp4", "rights":"CC BY 4.0"}]}
    Rights labels are provider declarations, not independent verification.
    """
    def __init__(self,store,endpoint):
        self.store=store
        self.endpoint=endpoint.strip()

    def items(self):
        if not self.endpoint:return []
        if not web_url(self.endpoint):
            raise ApiError('Community catalogue must use a valid HTTPS URL.')
        key='community:'+hashlib.sha256(self.endpoint.encode()).hexdigest()
        def load():
            data=decode(fetch(self.endpoint))
            if not isinstance(data,dict) or not isinstance(data.get('entries'),list):
                raise ApiError('Community catalogue must have an entries array.')
            result=[]
            for entry in data['entries']:
                if not isinstance(entry,dict):continue
                stream=entry.get('url','')
                rights=entry.get('rights','')
                if not isinstance(stream,str) or not isinstance(rights,str) or not rights.strip() or not web_url(stream):
                    continue
                # Only direct video/HLS links; no arbitrary plugin, executable or HTML URL.
                if not urllib.parse.urlsplit(stream).path.lower().endswith(('.mp4','.webm','.mkv','.m3u8')):
                    continue
                try:
                    aid=int(entry['anilist_id']);ep=int(entry['episode'])
                except (ValueError,TypeError,KeyError):continue
                if aid<1 or ep<1:continue
                result.append({'id':aid,'ep':ep,'url':stream,'rights':rights[:100],
                    'title':str(entry.get('title','Episode '+str(ep)))[:180],
                    'name':str(data.get('name','Community catalogue'))[:100]})
            return result
        return self.store.cached(key,900,load)

    def search(self,aid,ep):
        return [x for x in self.items() if x['id']==aid and x['ep']==ep]
