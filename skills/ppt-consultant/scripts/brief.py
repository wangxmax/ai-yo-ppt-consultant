"""Prefill the offline client brief. Use a new private output path."""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", type=Path)
    ap.add_argument("output", type=Path)
    a = ap.parse_args()
    template = (ROOT/"assets"/"brief.html").read_text(encoding="utf-8")
    values = json.loads(a.input.read_text(encoding="utf-8-sig"))
    names = set(re.findall(r'<(?:input|textarea|select)\b[^>]*\bname="([^"]+)"', template))
    if not isinstance(values, dict) or set(values) - names or any(not isinstance(v, str) for v in values.values()):
        ap.error("Use string fields from " + ", ".join(sorted(names)))
    if "research" in values:
        choices = {"A": "仅依据客户材料", "B": "客户材料为主，允许公开补充", "C": "允许独立研究"}
        values["research"] = choices.get(values["research"].strip().upper(), values["research"])
    if "research" in values and values["research"] not in re.findall(
            r'name="research" value="([^"]+)"', template):
        ap.error("Unknown research option. Use the exact option in K01.")
    for key, options in re.findall(r'<select name="([^"]+)">(.*?)</select>', template):
        if key in values and values[key] not in re.findall(r'<option>(.*?)</option>', options):
            ap.error(f"Unknown choice for {key}. Use an exact option from brief.html.")
    data = json.dumps(values, ensure_ascii=False).replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    key = 'id="preset">{}</script>'
    if template.count(key) != 1:
        ap.error("Missing unique preset slot")
    with a.output.open("x", encoding="utf-8") as out:
        out.write(template.replace(key, 'id="preset">'+data+'</script>'))

if __name__ == "__main__":
    main()
