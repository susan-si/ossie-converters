"""Regenerate every SVG under ../images: python3 source-analysis/tools/gen_all.py [gen_10 ...]"""
import importlib
import pathlib
import sys

here = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(here))
only = set(sys.argv[1:])
for script in sorted(here.glob("gen_[0-9]*.py")):
    if only and script.stem not in only:
        continue
    module = importlib.import_module(script.stem)
    for name in dir(module):
        fn = getattr(module, name)
        if callable(fn) and getattr(fn, "__module__", None) == script.stem and not name.startswith("_"):
            fn()
    print("generated", script.name)
