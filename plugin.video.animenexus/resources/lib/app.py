"""Kodi navigation. All provider calls are explicit, and playback is delegated."""
import html
import os
import re
import sys
import urllib.parse
import webbrowser

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin
import xbmcvfs

from .core import (ApiError, Catalog, Store, PublisherSearch, CommunityCatalog, GENRES, CHANNELS, PLAYLISTS,
    title, released_count, streaming_links, youtube_id, youtube_route, web_url)

from .free_index import FreeIndex

ADDON=xbmcaddon.Addon()
BASE=sys.argv[0]
HANDLE=int(sys.argv[1])
PROFILE=xbmcvfs.translatePath(ADDON.getAddonInfo('profile'))
os.makedirs(PROFILE,exist_ok=True)
STORE=Store(os.path.join(PROFILE,'nexus.db'))
CAT=Catalog(STORE)
DIALOG=xbmcgui.Dialog()
ENGLISH=ADDON.getSettingBool('english_titles')

def url(action,**params):
    return BASE+'?'+urllib.parse.urlencode(dict(action=action,**params))

def name(m):
    return title(m,ENGLISH)

def notify(message):
    DIALOG.notification('Anime Nexus',message,xbmcgui.NOTIFICATION_INFO,4000)

def add(label,action,folder=True,art=None,info=None,context=None,**params):
    li=xbmcgui.ListItem(label=label)
    if art:li.setArt(art)
    if info:
        tag=li.getVideoInfoTag()
        tag.setTitle(info.get('title',label))
        tag.setPlot(info.get('plot',''))
        tag.setMediaType(info.get('mediatype','video'))
        if info.get('tvshowtitle'):tag.setTvShowTitle(info['tvshowtitle'])
        if info.get('episode'):tag.setEpisode(int(info['episode']))
        if info.get('playcount') is not None:tag.setPlaycount(info['playcount'])
        if info.get('year'):tag.setYear(int(info['year']))
        if info.get('genres'):tag.setGenres(info['genres'])
        if info.get('duration'):tag.setDuration(int(info['duration']))
    if context:li.addContextMenuItems(context)
    xbmcplugin.addDirectoryItem(HANDLE,url(action,**params),li,isFolder=folder)

def play_item(label,vid,thumb='',context=None):
    li=xbmcgui.ListItem(label=label)
    li.setProperty('IsPlayable','true')
    if thumb:li.setArt({'thumb':thumb})
    if context:li.addContextMenuItems(context)
    # Direct delegation allows the installed YouTube add-on to resolve the stream.
    xbmcplugin.addDirectoryItem(HANDLE,youtube_route(vid),li,isFolder=False)

def art(m):
    cover=m.get('coverImage') or {}
    poster=cover.get('extraLarge') or cover.get('large') or ''
    return {'poster':poster,'thumb':poster,'fanart':m.get('bannerImage') or poster}

def info(m):
    description=html.unescape(re.sub(r'<[^>]+>','',m.get('description') or ''))
    return {'title':name(m),'plot':description,'year':(m.get('startDate') or {}).get('year'),
            'mediatype':'movie' if m.get('format')=='MOVIE' else 'tvshow',
            'genres':m.get('genres') or [], 'duration':(m.get('duration') or 0)*60}

def community():
    return CommunityCatalog(STORE,ADDON.getSetting('community_catalogue'))

def direct_item(v,context=None):
    item=xbmcgui.ListItem(label=v['name']+' • '+v['title']+' ['+v['rights']+']')
    item.setProperty('IsPlayable','true')
    if context:item.addContextMenuItems(context)
    xbmcplugin.addDirectoryItem(HANDLE,v['url'],item,isFolder=False)

def community_list():
    for v in community().items():direct_item(v)
    done('videos')

def media_item(m):
    label=name(m)
    suffix=m.get('format')
    if suffix and suffix!='TV':
        label+='  •  '+suffix.replace('_',' ')
    ctx=[('Add to My Anime','RunPlugin('+url('save',id=m['id'])+')'),
         ('Remove from My Anime','RunPlugin('+url('remove',id=m['id'])+')')]
    add(label,'detail',art=art(m),info=info(m),context=ctx,id=m['id'])

def done(content=None):
    if content:xbmcplugin.setContent(HANDLE,content)
    xbmcplugin.endOfDirectory(HANDLE,cacheToDisc=False)

def menu():
    for label,kind in [('Trending Anime','trending'),('Popular Anime','popular'),('Top Rated','top'),
            ('Currently Airing','airing'),('Upcoming Anime','upcoming'),('Anime Movies','movies'),
            ('OVA, ONA & Specials','ova')]:
        add(label,'catalog',kind=kind,page=1)
    add('Genres','genres')
    add('Free Episode Index (browse by available sources)','free_index')
    add('Free Online Publishers','publishers')
    if ADDON.getSetting('community_catalogue').strip():add('Community Online Catalogue','community')
    add('Search Anime','search')
    add('My Anime / Watchlist','watchlist')
    add('Settings','settings',False)
    add('Clear Metadata Cache','clear',False)
    done()

def searcher():
    return PublisherSearch(STORE,ADDON.getSetting('youtube_key').strip(),
            ADDON.getSetting('region').upper().strip(),ADDON.getSettingBool('asia_sources'))

def index():
    return FreeIndex(STORE,ADDON.getSetting('region').strip().upper())

def youtube_ready():
    if xbmc.getCondVisibility('System.HasAddon(plugin.video.youtube)'):return True
    add('Install YouTube from the official Kodi repository to play these videos','help_youtube',False)
    return False

def list_page(kind,page,term=''):
    data=CAT.page(kind,page,term)
    for m in data.get('media',[]):media_item(m)
    if data.get('pageInfo',{}).get('hasNextPage'):
        add('Next Page','catalog',kind=kind,page=page+1,term=term)
    if not data.get('media'):notify('No anime found.')
    done('tvshows')

def detail(aid,page=1):
    m=CAT.detail(aid)
    total=released_count(m)
    watched=STORE.watched(aid)
    add('Find free sources for first episode','all_sources',id=aid,art=art(m))
    add('More provider links (may require payment / browser)','provider_links',id=aid,art=art(m))
    if total:
        start=(page-1)*50+1
        for ep in range(start,min(start+49,total)+1):
            label='Watch movie' if m.get('format')=='MOVIE' else 'Episode %s'%ep
            if ep in watched:label+='  [Watched]'
            ctx=[('Toggle watched','RunPlugin('+url('toggle',id=aid,ep=ep)+')')]
            add(label,'sources',id=aid,ep=ep,art=art(m),context=ctx,info={
                'title':label,'plot':info(m)['plot'],'tvshowtitle':name(m),'episode':ep,
                'mediatype':'episode' if m.get('format')!='MOVIE' else 'movie','playcount':int(ep in watched)})
        if start+49<total:add('More Episodes','detail',id=aid,page=page+1)
    else:
        add('Episode count not available yet','message',False,msg='No released episode count is available from AniList.')
    if (m.get('relations') or {}).get('edges'):
        add('Related Anime / Seasons','related',id=aid)
    add('Add to My Anime','save',False,id=aid)
    done('episodes')

def free_sources(aid,ep=None):
    m=CAT.detail(aid)
    ep=ep or 1
    ytreq=youtube_ready()
    count=0
    seen=set()
    context=[('Toggle watched for episode %s'%ep,'RunPlugin('+url('toggle',id=aid,ep=ep)+')')]
    def video(source,qualifier=''):
        nonlocal count
        vid=source.get('video')
        if not vid or vid in seen:return
        seen.add(vid)
        if ytreq:
            count+=1
            play_item(source['name']+' • '+source['title']+qualifier,vid,source.get('thumb',''),context)
    for source in streaming_links(m,ep):
        if source['video']:video(source)
    try:
        for v in community().search(aid,ep):
            count+=1;direct_item(v,context)
    except ApiError as exc:
        add('Community catalogue unavailable','message',False,msg=str(exc))
    errors=[]
    try:
        for source in index().search(m,ep):
            qualifier=' [listed for your region]' if source['relation'] else ' [region unverified]'
            video(source,qualifier)
    except ApiError as exc:
        errors.append(str(exc))
    provider=searcher()
    if provider.key:
        try:
            for source in provider.search(m,ep):video(source)
        except ApiError as exc:
            errors.append('Additional publisher search: '+str(exc))
    if not seen:
        for source in provider.search_recent(m,ep):video(source,' [availability unverified]')
    if not count:
        reason='YouTube add-on is required for the listed sources.' if seen and not ytreq else (
            'No matching episode was found in the free index or publisher feeds. '
            'Some anime have no free authorised source in your region. Try Free Episode Index to browse listed sources.')
        if errors:reason+=' Provider errors: '+'; '.join(errors)
        add('No playable source found for '+('this movie' if m.get('format')=='MOVIE' else 'episode '+str(ep)),
            'message',False,msg=reason)
    elif errors:
        add('Some providers could not be checked','message',False,msg='; '.join(errors))
    add('Free Episode Index (browse by available sources)','free_index')
    add('Browse Free Online Publishers','publishers')
    links=streaming_links(m,ep)
    if links or any(e.get('type')=='STREAMING' for e in m.get('externalLinks') or []):
        add('Other legal provider links (may require subscription)','provider_links',id=aid,ep=ep)
    done('videos')

def free_index():
    groups=index().groups()
    for group in groups:
        add(group['label']+' ('+str(group['count'])+' listed videos)','index_episodes',
            art={'thumb':group['thumb']},group=group['group'])
    if not groups:notify('No supported free episodes listed for your region.')
    done('videos')

def index_episodes(group):
    ready=youtube_ready()
    for source in index().episodes(group):
        if ready:
            play_item(source['title']+(' [region listed]' if source['relation'] else ' [region unverified]'),source['video'],source['thumb'])
    done('videos')

def site_entry(label,link):
    if not web_url(link):return
    vid=youtube_id(link)
    if vid and xbmc.getCondVisibility('System.HasAddon(plugin.video.youtube)'):
        play_item(label,vid)
    else:
        add(label+'  [Website]','website',False,link=link)

def provider_links(aid,ep=0):
    m=CAT.detail(aid)
    for e in (streaming_links(m,ep) if ep else (m.get('streamingEpisodes') or [])):
        site_entry((e.get('name') or e.get('site') or 'Provider')+' • '+(e.get('title') or 'Episode'),e.get('url') or '')
    for e in m.get('externalLinks') or []:
        if e.get('type')=='STREAMING':
            site_entry(e.get('site') or 'Streaming provider',e.get('url') or '')
    done()

def publishers():
    ready=youtube_ready()
    for label,pid in PLAYLISTS:
        if not ready:continue
        item=xbmcgui.ListItem(label=label)
        item.setProperty('IsPlayable','true')
        xbmcplugin.addDirectoryItem(HANDLE,'plugin://plugin.video.youtube/play/?playlist_id='+pid+'&play=1',item,isFolder=False)
    for label,cid,_ in searcher().channels:
        add(label+' — latest official uploads','publisher_feed',cid=cid)
    add('How to search more free episodes','message',False,
        msg='Automatic free-index and recent-publisher searches work without an Anime Nexus API key. A YouTube Data API key enables a wider optional publisher search. YouTube playback itself may require setup.')
    done()

def feed(cid):
    ready=youtube_ready()
    for v in searcher().latest(cid):
        if ready:play_item(v['title'],v['video'],v.get('thumb',''))
    done('videos')

def open_website(link):
    if not web_url(link):raise ApiError('Invalid provider link.')
    # Do not pass untrusted URLs into a shell or interpolated Kodi builtin.
    # External browser availability varies on TV / appliance systems.
    try:
        opened=webbrowser.open(link)
    except Exception:
        opened=False
    if not opened:
        DIALOG.ok('Official provider',link+'\nOpen this address in the provider app or browser.')
    done()

def run():
    p=dict(urllib.parse.parse_qsl(sys.argv[2].lstrip('?')))
    action=p.get('action','menu')
    try:
        aid=int(p.get('id','0'));ep=int(p.get('ep','0'));page=max(1,int(p.get('page','1')))
        if action=='menu':menu()
        elif action=='catalog':list_page(p['kind'],page,p.get('term',''))
        elif action=='genres':
            for g in GENRES:add(g,'catalog',kind='genre',term=g,page=1)
            done()
        elif action=='search':
            text=DIALOG.input('Search anime')
            if text.strip():list_page('search',1,text.strip())
            else:done()
        elif action=='detail':detail(aid,page)
        elif action in ('sources','all_sources'):free_sources(aid,ep or 1)
        elif action=='provider_links':provider_links(aid,ep)
        elif action=='publishers':publishers()
        elif action=='free_index':free_index()
        elif action=='index_episodes':index_episodes(p['group'])
        elif action=='community':community_list()
        elif action=='publisher_feed':feed(p['cid'])
        elif action=='related':
            for edge in (CAT.detail(aid).get('relations') or {}).get('edges',[]):
                m=edge['node']
                if m and m.get('type')=='ANIME':media_item(m)
            done('tvshows')
        elif action=='watchlist':
            for m in STORE.lists():media_item(m)
            if not STORE.lists():notify('Add anime to your watchlist using the context menu.')
            done('tvshows')
        elif action=='save':
            STORE.add(CAT.detail(aid));notify('Added to My Anime');done()
        elif action=='remove':
            STORE.remove(aid);notify('Removed from My Anime');xbmc.executebuiltin('Container.Refresh');done()
        elif action=='toggle':
            state=STORE.toggle(aid,ep);notify('Marked watched' if state else 'Marked unwatched')
            xbmc.executebuiltin('Container.Refresh');done()
        elif action=='settings':ADDON.openSettings();done()
        elif action=='clear':STORE.clear();notify('Metadata cache cleared.');done()
        elif action=='website':open_website(p['link'])
        elif action=='help_youtube':
            DIALOG.ok('YouTube playback','Install the YouTube video add-on from the official Kodi Add-on Repository. Complete its account/API setup if required.');done()
        elif action=='message':DIALOG.ok('Anime Nexus',p.get('msg',''));done()
        else:raise ApiError('Unknown navigation action.')
    except ApiError as exc:
        DIALOG.ok('Anime Nexus',str(exc))
        xbmcplugin.endOfDirectory(HANDLE,succeeded=False,cacheToDisc=False)
    except Exception as exc:
        # Avoid logging API keys, provider URLs or private queries.
        xbmc.log('Anime Nexus: '+type(exc).__name__,xbmc.LOGERROR)
        DIALOG.ok('Anime Nexus','An unexpected error occurred. Try again or open Settings.')
        xbmcplugin.endOfDirectory(HANDLE,succeeded=False,cacheToDisc=False)
