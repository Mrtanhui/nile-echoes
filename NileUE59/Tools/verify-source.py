"""Read-only preservation check. Records counts and times, never save contents."""
import datetime as dt, json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
old=root.parent/'Nile-光影试玩-01/试玩/尼罗河回声·光影试玩.app'
profile=Path.home()/'Library/Application Support/NileEchoes-LightTrial-01'
started=dt.datetime.fromisoformat('2026-12-27T17:53:57+00:00').timestamp()
def check(paths):
    data=[p.stat() for p in paths if p.is_file()]
    assert data
    latest=max(s.st_mtime for s in data)
    return dict(files=len(data),last_change_utc=dt.datetime.fromtimestamp(latest,dt.timezone.utc).isoformat(timespec='seconds'),
          changes_since_session=sum(s.st_mtime>=started for s in data))
res=dict(check='Last modification times of original .app files and existing preference/save .plists; does not parse save contents.',
         original=check(old.rglob('*')),profile=check(profile.glob('*.plist')))
res['intact']=not res['original']['changes_since_session'] and not res['profile']['changes_since_session']
(root/'Reports/preservation.json').write_text(json.dumps(res,ensure_ascii=False,indent=2))
print(res)
