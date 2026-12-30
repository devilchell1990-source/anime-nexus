# Anime Nexus for Kodi

Version **0.1.1** — online source discovery update for Kodi 21 (Omega) and newer.

An original anime-focused video add-on: AniList discovery, episode navigation, free official online sources, and a local watchlist. No local media directory or debrid subscription is required. It uses published links and supported APIs rather than scraping unofficial streaming sites or bypassing provider access restrictions.

## Install on Kodi

1. Download [repository.animenexus-1.0.0.zip](https://raw.githubusercontent.com/devilchell1990-source/anime-nexus/main/repo/repository.animenexus/repository.animenexus-1.0.0.zip).
2. Save/copy it onto the Kodi device or an accessible network drive.
3. In Kodi, open **Settings → System → Add-ons**. Enable **Unknown sources** if you trust this repository.
4. **Add-ons → Install from zip file** and choose the downloaded repository ZIP.
5. **Install from repository → Anime Nexus Repository → Video add-ons → Anime Nexus → Install**.
6. For in-Kodi YouTube playback, install the **YouTube** video add-on from the official Kodi Add-on Repository and follow its API/account setup as needed.
7. Open **Anime Nexus** from Video add-ons. Use **Free Episode Index** to browse titles with listed official video links and **Free Online Publishers** for recent uploads. Use Search Anime to discover titles.

The repository index and direct ZIPs live in the GitHub `repo/` folder. Future versions can be installed through Kodi's repository update mechanism. The root `index.html` is intended for GitHub Pages (if the owner enables Pages from the main branch/root), which would provide a convenient Kodi File Manager source at `https://devilchell1990-source.github.io/anime-nexus/`.

Alternative one-off install: [plugin.video.animenexus-0.1.1.zip](https://raw.githubusercontent.com/devilchell1990-source/anime-nexus/main/repo/plugin.video.animenexus/plugin.video.animenexus-0.1.1.zip).

## New in 0.1.1

- Automatically searches the public, search-indexable anime.ad video sitemap for official YouTube video references, filtered by anime, episode number, runtime, and region when the index supplies restrictions. No Anime Nexus API key is needed.
- New **Free Episode Index** menu lists source-first series collections with region-eligible episode links. Unknown territorial status is explicitly labeled.
- Recent official publisher feed search runs as a fallback, with optional expanded YouTube API search.
- No media is downloaded or rehosted; playback relies on YouTube's own Kodi add-on and may still require setup. Indexed availability is not a guarantee of successful playback.

Reference: https://anime.ad/about/ and https://anime.ad/sitemap-videos.xml. The index reports only a subset of the complete anime universe. Use the region setting to reflect your actual location.

## Features

- Browse trending, popular, top-rated, airing and upcoming anime, movies, specials and genres; search by title.
- AniList catalogue, artwork, synopsis, related anime, and episode counts.
- Free online publisher feeds, including GUNDAM Channel INTL and Anime! on TMS. Optional Muse Asia and Ani-One Asia feeds (region restrictions may apply).
- Play supported YouTube videos through the existing Kodi YouTube addon.
- Optional publisher-specific episode search using your own YouTube Data API key. Filters out short clips, obvious trailers, inaccessible regions and non-embeddable results when API metadata is available. Keys are stored only in Kodi add-on settings, not in the repository.
- AniList legal streaming links shown separately; these may require a subscription, provider app, or browser and are **not** represented as guaranteed playable sources.
- Manual watchlist and watched/unwatched state, cached catalogue metadata, and next-page navigation.

**Limitations:** not every anime has a free legal online source; publisher availability changes by region, schedule, and membership. The curated Gundam playlist is time-limited. Latest upload feeds include non-episode videos as well. Source matching is heuristic; verify the title before playback. YouTube setup, network access and provider availability are required. There is no automatic progress reporting, Trakt integration or automatic next-episode playback in this preview. Website links may have to be opened manually on TV devices. No KissAnime-style unofficial source scraping or DRM bypass.

## Optional community catalogue

Anime Nexus can also load a third-party, user-configured HTTPS JSON catalogue of direct online videos with distribution permission. Set the catalogue URL in Settings. This is not a site scraper: the provider must publish its own direct video or HLS URLs with rights information and AniList IDs. Example schema (the domain is illustrative, not a live provider):

```json
{"name":"Community animation","entries":[{"anilist_id":123,"episode":1,"title":"Episode 1","url":"https://example.org/episode1.mp4","rights":"CC BY 4.0"}]}
```

Only HTTPS MP4, WebM, MKV and M3U8 direct links are accepted. The declared rights are displayed but are not independently verified. Use a catalogue you trust and have permission to access.

## Developer

Python 3.8+ in Kodi; standard library only. No API keys or user account files are included.

```sh
python -m unittest discover -s tests -v
python tools/build.py
```

The build generates ZIPs in `repo/`, the Kodi manifest and MD5, and a simple download index. The Kodi ZIPs each contain a single correctly named add-on directory at their root.

### API documentation
- [AniList API](https://docs.anilist.co/guide/graphql/)
- [AniList streaming episode schema](https://docs.anilist.co/reference/object/mediastreamingepisode)
- [YouTube Data API](https://developers.google.com/youtube/data/reference/rest/v3/search/list)
- [Kodi YouTube playback routes](https://kodi.wiki/view/Add-on:YouTube)
- [Kodi add-on structure](https://kodi.wiki/view/Add-on_structure)

**Verification:** local tests and packaging validation are included. Live Kodi playback has not yet been tested on a real Kodi device.
