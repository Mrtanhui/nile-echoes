from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).with_name("lighting.py")), init_globals={"NILE_TIME":2},run_name="__main__")
