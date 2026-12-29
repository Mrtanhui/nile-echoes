from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).with_name("cast_view.py")),init_globals={"NILE_SHOT":"night","NILE_DAY":2},run_name="__main__")
