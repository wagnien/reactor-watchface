"""Quick local check of watchface.xml against Google's WFF XSD (XSD 1.1).

Usage: python tools/validate_xsd.py <path to google/watchface clone> [format version, default 1]
Needs: pip install xmlschema. CI runs Google's full validator as well.
"""
import os, sys, xmlschema
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
wff, ver = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "1")
schema = xmlschema.XMLSchema11(f"{wff}/third_party/wff/specification/documents/{ver}/watchface.xsd")
errs = list(schema.iter_errors(f"{ROOT}/app/src/main/res/raw/watchface.xml"))
for e in errs[:10]:
    print("ERROR:", e.reason, "| at", e.path)
print("errors:", len(errs)); sys.exit(1 if errs else 0)
