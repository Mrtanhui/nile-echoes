"""Downsample the finished, checksum-verified PNG masters for the macOS V gallery."""
from pathlib import Path
import argparse, json, hashlib, tempfile, subprocess
A=Path(__file__).resolve().parents[1]
D=A/'Runtime/Gallery'
D.mkdir(parents=True,exist_ok=True)
ids=['street','river','hero','night']
ap=argparse.ArgumentParser()
ap.add_argument('--key',choices=ids)
ap.add_argument('--check',action='store_true',help='Verify existing JPEG exports without regenerating')
ap.add_argument('--game',type=Path,help='Optional packaged Gallery directory for byte comparison')
args=ap.parse_args()
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''):h.update(block)
    return h.hexdigest()
def read_info(p):
    out=subprocess.check_output(['sips','-g','all',str(p)],text=True)
    return {line.strip().split(': ',1)[0]:line.strip().split(': ',1)[1] for line in out.splitlines() if ': ' in line}
def validate(dest):
    meta=read_info(dest)
    assert meta['pixelWidth']=='2560' and meta['pixelHeight']=='1440'
    assert meta['space']=='RGB' and meta['profile']=='sRGB IEC61966-2.1'
    assert meta['hasAlpha']=='no' and meta['format']=='jpeg'
    assert meta['bitsPerSample']=='8' and meta['samplesPerPixel']=='3'
    # ImageIO uses the standard Exif ColorSpace=1 field for sRGB, and an ICC
    # block for other profiles. Accept either encoding after ColorSync validation.
    with dest.open('rb') as f:header=f.read(65536)
    exif_srgb=bytes.fromhex('a001 0003 00000001 0001 0000')
    assert b'ICC_PROFILE' in header or (b'Exif\x00\x00MM' in header and exif_srgb in header)
    return meta
rows=[]
for k in ([args.key] if args.key else ids):
    render=json.loads((A/'Checks'/(k+'-render.json')).read_text())
    source=A/'Frames'/render['frame']
    assert render['sha256']==digest(source) and render['render_size']==[3840,2160]
    assert read_info(source)['profile']=='sRGB IEC61966-2.1'
    dest=D/(k+'.jpg')
    if not args.check:
        with tempfile.TemporaryDirectory(prefix='export-',dir=str(A/'Checks')) as scratch:
            tmp=Path(scratch)/(k+'.jpg')
            subprocess.run(['sips','--resampleWidth','2560','--setProperty','format','jpeg','--setProperty','formatOptions','96',
                '--embedProfileIfNone','/System/Library/ColorSync/Profiles/sRGB Profile.icc',str(source),'--out',str(tmp)],
                check=True,stdout=subprocess.DEVNULL)
            validate(tmp)
            if not dest.exists() or digest(dest)!=digest(tmp):tmp.replace(dest)
    properties=validate(dest)
    report=dict(key=k,source=source.name,source_sha256=render['sha256'],output=dest.name,
        bytes=dest.stat().st_size,sha256=digest(dest),quality=96,sips=properties)
    if args.check:
        earlier=json.loads((A/'Checks'/(k+'-gallery.json')).read_text())
        assert report==earlier,'Export differs from prior evidence'
    else:
        (A/'Checks'/(k+'-gallery.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    if args.game:assert digest(args.game/dest.name)==report['sha256']
    rows.append(report)
    print(k,report['bytes'],report['sha256'][:12],flush=True)
if not args.key:
    (A/'Checks/game-gallery.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
