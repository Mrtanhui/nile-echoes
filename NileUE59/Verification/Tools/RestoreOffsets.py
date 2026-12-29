from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from install_offsets import install
install(restore=True)
