"""Check every [SOURCE] and function used in watchface.xml exists in Google's DWF registry for the given format version."""
import re, sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
reg = open(os.path.join(sys.argv[1], "tools/dwf-validator/src/commonMain/kotlin/com/google/wear/watchface/validator/expression/VersionRegistry.kt")).read()
ver = int(sys.argv[2]) if len(sys.argv) > 2 else 2
known = {k: int(v) for k, v in re.findall(r'"([A-Z0-9_.{}a-z]+)" to VersionRange\((\d+)', reg)}
xml = open(f"{ROOT}/app/src/main/res/raw/watchface.xml").read()
bad = 0
for s in sorted(set(re.findall(r"\[([A-Z][A-Z0-9_.]*)\]", xml))):
    if s.startswith("COMPLICATION."):
        continue
    if s not in known or known[s] > ver:
        print("unknown/too new source:", s); bad += 1
for f in sorted(set(re.findall(r"\b([a-z]+)\(", xml))):
    if not any(k.startswith(f + "{") for k in known):
        print("unknown function:", f); bad += 1
print("sources/functions OK" if not bad else f"{bad} problems")
sys.exit(1 if bad else 0)
