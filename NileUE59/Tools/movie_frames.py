"""Keep transient 1080p PNGs in the user's temporary area. Save verification and edit lists permanently."""
import tempfile
from pathlib import Path
def sources(report):
    marker=report/'temporary-frames.txt'
    if not marker.is_file():return report
    folder=Path(marker.read_text().strip())
    if not folder.is_dir():
        raise FileNotFoundError('Frame cache expired. Record fresh sources in a new group with Tools/reel.sh. '+str(report))
    assert folder.resolve().parent==Path(tempfile.gettempdir()).resolve()
    assert folder.name.startswith('nile-frames-'+report.name+'.') and folder.is_absolute()
    return folder
def initial_frame(report,number):
    return sources(report)/f'frame-{number:06d}.png'
