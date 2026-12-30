"""Build deterministic Kodi add-on and repository ZIPs plus update index."""
from pathlib import Path
import hashlib, shutil, zipfile, xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'repo'
OUT.mkdir(exist_ok=True)
ids=['plugin.video.animenexus','repository.animenexus']
addons=ET.Element('addons')
archives={}
for aid in ids:
    folder=ROOT/aid
    xml=ET.parse(folder/'addon.xml').getroot()
    assert xml.attrib['id']==aid
    addons.append(xml)
    target=OUT/aid
    target.mkdir(exist_ok=True)
    filename=aid+'-'+xml.attrib['version']+'.zip'
    with zipfile.ZipFile(target/filename,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(folder.rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc':
                spec=zipfile.ZipInfo(p.relative_to(ROOT).as_posix(),date_time=(2020,1,1,0,0,0))
                spec.compress_type=zipfile.ZIP_DEFLATED
                z.writestr(spec,p.read_bytes())
    if (folder/'icon.png').exists():shutil.copyfile(folder/'icon.png',target/'icon.png')
    archives[aid]=target/filename
    print(target/filename)
ET.indent(addons,space='  ')
data=ET.tostring(addons,encoding='utf-8',xml_declaration=True)
(OUT/'addons.xml').write_bytes(data)
(OUT/'addons.xml.md5').write_text(hashlib.md5(data).hexdigest(),encoding='ascii')
# Publish flat ZIP links at the site root for Kodi's HTTP directory browser.
repo_zip=archives['repository.animenexus']
plugin_zip=archives['plugin.video.animenexus']
for archive in (repo_zip,plugin_zip):
    # Remove obsolete root copies only; keep version history inside repo/.
    for old in ROOT.glob(archive.name.rsplit('-',1)[0]+'-*.zip'):
        if old.name != archive.name:
            old.unlink()
    shutil.copyfile(archive,ROOT/archive.name)
(ROOT/'.nojekyll').write_text('',encoding='utf-8')
(ROOT/'index.html').write_text(
    '<!doctype html>\n<html lang="en">\n<head><meta charset="utf-8"><title>Index of /anime-nexus/</title></head>\n'
    '<body><h1>Index of /anime-nexus/</h1><hr><pre>\n'
    + ''.join('<a href="'+archive.name+'">'+archive.name+'</a>\n' for archive in (repo_zip,plugin_zip))
    + '</pre><hr></body>\n</html>\n',
    encoding='utf-8')
