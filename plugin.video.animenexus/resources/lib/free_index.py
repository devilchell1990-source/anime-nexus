"""Reference links from anime.ad's public video sitemap; no video downloads.

anime.ad describes its catalogue as official YouTube channel uploads, embedded
using YouTube's player. The website publishes search-indexable metadata.
We store only the information necessary for discovery and delegate playback
to the Kodi YouTube add-on. Availability is not guaranteed.
"""
import collections
import io
import re
import urllib.parse
import xml.etree.ElementTree as ET

from .core import ApiError, aliases, episode_number, fetch, normal

SITEMAP='https://anime.ad/sitemap-videos.xml'
NS={'s':'http://www.sitemaps.org/schemas/sitemap/0.9',
    'v':'http://www.google.com/schemas/sitemap-video/1.1'}
PROMOTIONAL=re.compile(r'\b(?:trailer|teaser|preview|recap|reaction|review|interview|panel|shorts|watch party|behind the scenes|opening|ending|clip|at a time|commentary|retrospective)\b',re.I)
GENERIC_GROUPS={'full anime episodes','latest content','anime industry interviews'}
SUFFIXES={'english sub','english dub','en dub','en sub','eng sub','eng dub','dub','sub','full episodes',
          'w subtitles','with subtitles','hd remaster','multi subs','english','english dubbed',
          'english subtitled','full episode'}
# Known titles with localized release names, matched exactly rather than substrings.
ALTERNATE={
 'rokushin gattai godmars':'god mars',
 'tsukumogami kashimasu':'we rent tsukumogami',
 'dokonjou gaeru':'the gutsy frog',
 'shijou saikyou no deshi kenichi':'kenichi the mightiest disciple',
 'versailles no bara':'lady oscar the rose of versailles',
 'cat s eye':'cat s eye',
}
def stripped_group(slug):
    value=normal(slug)
    # Remove only recognized trailing language / presentation markers.
    while True:
        new=value
        for suffix in sorted(SUFFIXES,key=len,reverse=True):
            if value.endswith(' '+suffix):
                new=value[:-len(suffix)-1]
                break
        if new==value:return value
        value=new

def id_from_player(url):
    try:
        u=urllib.parse.urlsplit(url)
        if u.scheme!='https' or u.hostname not in ('www.youtube.com','youtube.com','www.youtube-nocookie.com','youtube-nocookie.com') or u.username or u.password:
            return None
        m=re.fullmatch(r'/embed/([A-Za-z0-9_-]{11})/?',u.path)
        return m.group(1) if m else None
    except ValueError:return None

def parse_sitemap(data):
    rows=[]
    try:
        for _,el in ET.iterparse(io.BytesIO(data),events=('end',)):
            if el.tag!='{'+NS['s']+'}url':continue
            loc=el.findtext('s:loc','',NS)
            u=urllib.parse.urlsplit(loc)
            if u.scheme!='https' or u.hostname!='anime.ad' or u.username or u.password:
                el.clear();continue
            parts=u.path.strip('/').split('/')
            if len(parts)!=3 or parts[0]!='videos' or not re.fullmatch(r'[a-z0-9-]+',parts[1]):
                el.clear();continue
            for v in el.findall('v:video',NS):
                pl=v.find('v:player_loc',NS)
                if pl is None or pl.get('allow_embed','yes')=='no':continue
                vid=id_from_player(pl.text or '')
                if not vid:continue
                title=v.findtext('v:title','',NS).strip()
                try:duration=int(v.findtext('v:duration','0',NS))
                except ValueError:continue
                if duration<240 or duration>18000 or not title or PROMOTIONAL.search(title) or PROMOTIONAL.search(parts[1].replace('-',' ')):
                    continue
                restrict=v.find('v:restriction',NS)
                relation=restrict.get('relationship','') if restrict is not None else ''
                countries=(restrict.text or '').upper().split() if restrict is not None else []
                if restrict is not None and relation not in ('allow','deny'):continue
                rows.append({'video':vid,'title':title[:300],'group':parts[1],'duration':duration,
                    'ep':episode_number(title),'relation':relation,'countries':countries,
                    'name':'Anime.ad • official video','thumb':'https://i.ytimg.com/vi/'+vid+'/hqdefault.jpg',
                    'reference':loc})
            el.clear()
    except (ET.ParseError,ValueError):
        raise ApiError('Free episode index is unavailable or malformed.') from None
    if not rows:raise ApiError('Free episode index returned no supported video links.')
    return rows

def region_allowed(row,region):
    countries=row['countries']
    return (region in countries if row['relation']=='allow' else region not in countries if row['relation']=='deny' else True)

def series_matches(media,row):
    aa=aliases(media)
    aa.update(ALTERNATE[t] for t in list(aa) if t in ALTERNATE)
    group=stripped_group(row['group'])
    if group in aa:return True
    # Sonic X's English publisher uses continuous numbers across these three
    # release playlists. Do not assume all anime use that convention.
    if 'sonic x' in aa:
        m=re.fullmatch(r'sonic x season ([123])',group)
        if m and row['ep'] is not None:
            s=int(m.group(1))
            return 26*(s-1)<row['ep']<=26*s
    # Generic collections need the full title before the explicit episode marker.
    # Never match a sequel by merely containing the base title.
    if group in GENERIC_GROUPS:
        before=re.split(r'\b(?:episode|ep)[.\s_-]*\d{1,4}\b',row['title'],maxsplit=1,flags=re.I)[0]
        return normal(before) in aa
    return False

def match_rows(rows,media,episode,region):
    result=[];seen=set()
    expected=int(media.get('duration') or (75 if media.get('format')=='MOVIE' else 23))*60
    for row in rows:
        if row['video'] in seen or not region_allowed(row,region) or not series_matches(media,row):continue
        # Multiple-part compilations and unrelated clips are not single episodes.
        if not max(240,expected*.60)<=row['duration']<=expected*1.85:continue
        if media.get('format')=='MOVIE':
            if not re.search(r'\b(?:full movie|full film)\b',row['title'],re.I):continue
        elif row['ep']!=episode:continue
        seen.add(row['video']);result.append(row)
    return result

class FreeIndex:
    def __init__(self,store,region='GB'):
        self.store=store
        self.region=region if re.fullmatch(r'[A-Z]{2}',region) else 'GB'

    def rows(self):
        # The public sitemap is a single document, fetched at most once/day.
        # Only reference link metadata is cached, never descriptions or video bytes.
        def load():
            return parse_sitemap(fetch(SITEMAP,max_bytes=24_000_000,timeout=25))
        return self.store.cached('free-index-v1',86400,load)

    def search(self,media,ep):
        return match_rows(self.rows(),media,ep,self.region)

    def groups(self):
        groups=collections.defaultdict(list)
        for row in self.rows():
            if not region_allowed(row,self.region) or stripped_group(row['group']) in GENERIC_GROUPS:
                continue
            if row['duration']<480 or row['duration']>7200:continue
            groups[row['group']].append(row)
        result=[]
        for slug,rows in groups.items():
            # Require at least two distinct numbered long videos to avoid promotional collections.
            if len({r['ep'] for r in rows if r['ep'] is not None})<2:continue
            result.append({'group':slug,'label':slug.replace('-',' ').title(),'count':len(rows),'thumb':rows[0]['thumb']})
        return sorted(result,key=lambda x:x['label'])

    def episodes(self,group):
        if not re.fullmatch(r'[a-z0-9-]+',group):raise ApiError('Invalid catalogue group.')
        seen=set();result=[]
        for r in self.rows():
            if r['group']!=group or not region_allowed(r,self.region) or not 480<=r['duration']<=7200 or r['video'] in seen:continue
            seen.add(r['video']);result.append(r)
        return sorted(result,key=lambda r:(r['ep'] is None,r['ep'] or 0,r['title']))
