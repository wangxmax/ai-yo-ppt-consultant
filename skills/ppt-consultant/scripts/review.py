"""Create or re-evaluate a K07 checklist. No file contents are verified here."""
from pathlib import Path
import argparse
import json

IDS = [f"{k}{j:02}" for k in "ABCD" for j in range(1, 6)]
MUST = {"A01","A02","B01","B03","D05"}
CHOICES = {"通过","待验证","不适用","P0","P1","P2"}

def empty():
    return dict(schema="k07.1", name="", rev="", scope="", risk=False,
                rows=[dict(id=i, value="待验证", note="") for i in IDS])

def verdict(data):
    if not isinstance(data,dict) or data.get("schema")!="k07.1" or type(data.get("risk")) is not bool:
        raise ValueError("需要 k07.1 记录和布尔型 risk")
    rows = data.get("rows")
    if not isinstance(rows,list) or len(rows)!=20 or any(not isinstance(r,dict) for r in rows) or [r.get("id") for r in rows]!=IDS:
        raise ValueError("应包含按顺序排列的 20 个检查项")
    missing = []
    for k,n in [("name",140),("rev",140),("scope",240)]:
        v = data.get(k)
        if not isinstance(v,str) or len(v)>n:
            raise ValueError("字段不正确或超长 " + k)
        if not v.strip():
            missing.append(k)
    groups = {}
    for row in rows:
        i, s, note = row["id"],row.get("value"),row.get("note")
        if not isinstance(s,str) or s not in CHOICES or not isinstance(note,str) or (i in MUST and s=="不适用"):
            raise ValueError("状态或证据字段不正确 "+i)
        if not note.strip():
            missing.append(i)
        groups.setdefault(s,[]).append(i)
    if data["risk"] or "P0" in groups:
        state = "暂停交付"
    elif "P1" in groups:
        state = "退回修改"
    elif missing or "待验证" in groups:
        state = "待验证"
    else:
        state = "可以交付"
    return dict(verdict=state,missing=missing,groups=groups,stale="verdict" in data and state!=data["verdict"])

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("record",type=Path)
    ap.add_argument("--init",action="store_true",help="Create a new blank checklist")
    a=ap.parse_args()
    try:
        if a.init:
            with a.record.open("x",encoding="utf-8") as f:
                json.dump(empty(),f,ensure_ascii=False,indent=2)
        else:
            result=verdict(json.loads(a.record.read_text(encoding="utf-8-sig")))
            print(json.dumps(result,ensure_ascii=False,indent=2))
    except (ValueError,OSError) as exc:
        ap.error(str(exc))

if __name__=="__main__":
    main()
