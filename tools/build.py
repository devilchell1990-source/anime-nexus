"""Build deterministic Kodi add-on and repository ZIPs plus update index."""
from pathlib import Path
import hashlib, shutil, zipfile, xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'repo'
OUT.mkdir(exist_ok=True)
ids=['plugin.video.animenexus','repository.animenexus']
addons=ET.Element('addons')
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
    print(target/filename)
ET.indent(addons,space='  ')
data=ET.tostring(addons,encoding='utf-8',xml_declaration=True)
(OUT/'addons.xml').write_bytes(data)
(OUT/'addons.xml.md5').write_text(hashlib.md5(data).hexdigest(),encoding='ascii')
repo_zip=next((OUT/'repository.animenexus').glob('*.zip'))
plugin_zip=next((OUT/'plugin.video.animenexus').glob('*.zip'))
(ROOT/'index.html').write_text(
    '<!doctype html><html lang="en"><meta charset="utf-8"><title>Anime Nexus Kodi Repository</title>'
    '<h1>Anime Nexus Kodi Repository</h1><ul><li><a href="repo/'+repo_zip.relative_to(OUT).as_posix()+'">'+repo_zip.name+
    '</a></li><li><a href="repo/'+plugin_zip.relative_to(OUT).as_posix()+'">'+plugin_zip.name+'</a></li></ul></html>',
    encoding='utf-8')
