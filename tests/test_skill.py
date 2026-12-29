"""Offline regression tests. Fixtures use synthetic text and minimal OPC test parts."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(os.environ.get("SKILL_DIR", Path(__file__).resolve().parents[1] / "skills" / "ppt-consultant"))
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import profile_check
import review


def synthetic_opc(path, missing=False, embedded=True, body="模拟"):
    # Parsed by the structural inspector only. Not a presentation for a viewer.
    def rel(kind, target):
        return f'<Relationships><Relationship Id="r1" Type="urn:test/{kind}" Target="{target}"/></Relationships>'

    with ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("_rels/.rels", rel("officeDocument", "ppt/presentation.xml"))
        z.writestr("ppt/presentation.xml", '<presentation xmlns:r="urn:r"><sldSz cx="120" cy="90"/>'
                  '<sldIdLst><sldId id="256" r:id="r1"/></sldIdLst></presentation>')
        z.writestr("ppt/_rels/presentation.xml.rels", rel("slide", "slides/s.xml"))
        z.writestr("ppt/slides/s.xml", '<sld><cSld><spTree><sp><nvSpPr><cNvPr name="Title" id="2"/>'
                  f'</nvSpPr><txBody><p><t>{body}</t></p></txBody></sp></spTree></cSld></sld>')
        z.writestr("ppt/slides/_rels/s.xml.rels", rel("slideLayout", "../layouts/l.xml"))
        z.writestr("ppt/layouts/l.xml", "<sldLayout/>")
        z.writestr("ppt/layouts/_rels/l.xml.rels", rel("slideMaster", "../masters/m.xml"))
        if not missing:
            z.writestr("ppt/masters/m.xml", "<sldMaster/>")
        if embedded:
            z.writestr("ppt/slides/charts/embeddings/book.xlsx", b"counter-only")


def synthetic_pdf(path, words):
    # Synthetic single-page PDF for extraction and page/render checks.
    stream = b"BT /F 22 Tf 10 80 Td (" + words + b") Tj ET"
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 150] /Contents 4 0 R "
               b"/Resources << /Font << /F 5 0 R >> >> >>",
               b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    data = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data.extend(b"%d 0 obj\n" % i + obj + b"\nendobj\n")
    xref = len(data)
    data.extend(b"xref\n0 6\n0000000000 65535 f \n")
    for offset in offsets:
        data.extend(b"%010d 00000 n \n" % offset)
    data.extend(b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n" % xref + b"%%EOF\n")
    path.write_bytes(data)


class Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.deck = self.path / "test.pptx"

    def cli(self, script, *args, ok=True):
        result = subprocess.run([sys.executable, str(SCRIPTS / (script + ".py")), *map(str, args)],
                                cwd=self.path, capture_output=True, text=True, encoding="utf-8",
                                env={**os.environ, "PYTHONUTF8": "1"}, timeout=45)
        self.assertEqual(result.returncode == 0, ok, result.stderr + result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout

    def test_resources(self):
        s = (ROOT / "SKILL.md").read_text("utf-8")
        self.assertTrue(s.startswith("---\nname: ppt-consultant\n"))
        self.assertIn("默认先确认一次", s)
        for link in re.findall(r"\]\(([^)]+)\)", s):
            self.assertTrue((ROOT / link).is_file(), link)
        cases = (ROOT / "references/K08-learning.md").read_text("utf-8")
        self.assertEqual(re.findall(r"^\| T(\d+)", cases, re.M), [f"{n:02}" for n in range(1, 25)])

    def test_gallery(self):
        md = (ROOT / "references/layouts.md").read_text("utf-8")
        html = (ROOT / "assets/layouts.html").read_text("utf-8")
        expected = [f"L{n:02}" for n in range(1, 37)]
        self.assertEqual(re.findall(r"^\| (L\d\d)", md, re.M), expected)
        self.assertEqual(re.findall('id="(L[0-9]+)"', html), expected)

    def test_private_data(self):
        p = json.loads((ROOT / "assets/client-profile.json").read_text("utf-8"))
        self.assertFalse(p["client_key"] or p["template"]["reference"])
        for f in ROOT.rglob("*"):
            self.assertFalse(f.is_symlink())
            self.assertNotIn(f.suffix.lower(), {".pptx", ".ppt", ".pdf", ".xlsx", ".docx", ".zip", ".env"})
            if f.is_file() and f.suffix in {".md", ".py", ".html", ".json", ".yaml", ".svg"}:
                self.assertNotRegex(f.read_text("utf-8"), r"libfile_[a-f0-9]{20,}|/workspace/scratch/|/home/agent/|/mnt/data/")

    def test_brief(self):
        j, h = self.path / "demo.json", self.path / "result.html"
        for mode in ("仅依据客户材料", "客户材料为主，允许公开补充", "允许独立研究"):
            payload = {"research": mode, "topic": "</script><script>中文</script>"}
            j.write_text(json.dumps(payload), "utf-8")
            self.cli("brief", j, h)
            doc = h.read_text("utf-8")
            self.assertNotIn(payload["topic"], doc)
            self.assertEqual(json.loads(re.search(r'id="preset">(.*?)</script>', doc).group(1)), payload)
            h.unlink()

    def test_unknown_permission(self):
        j = self.path / "demo.json"
        for data in ({"research": "yes"}, {"unexpected": "ABC"}, {"mode": []}):
            j.write_text(json.dumps(data), "utf-8")
            self.cli("brief", j, "out.html", ok=False)
            self.assertFalse((self.path / "out.html").exists())

    def test_review(self):
        record = review.empty()
        record.update(name="demo", rev="1", scope="demo")
        for row in record["rows"]:
            row.update(value="通过", note="模拟依据")
        for state, verdict in (("P0", "暂停交付"), ("P1", "退回修改"), ("待验证", "待验证"), ("P2", "可以交付")):
            record["rows"][0]["value"] = state
            self.assertEqual(review.verdict(record)["verdict"], verdict)
        record["rows"][0].update(value="通过", note="")
        self.assertEqual(review.verdict(record)["verdict"], "待验证")

    def test_profile_isolation(self):
        data = dict(schema="ppt-consultant.profile.v1", client_key="demo", allowed_scope="team",
                    template=dict(reference="demo.pptx", version="3"),
                    confirmation=dict(scope="team", state="confirmed", confirmed_by="owner", confirmed_at="2026-01-01"))
        args = ["demo", "team", "demo.pptx", "3"]
        profile_check.validate(data, *args)
        for i in range(len(args)):
            wrong = args.copy()
            wrong[i] = "different"
            with self.assertRaises(ValueError):
                profile_check.validate(data, *wrong)
        data["confirmation"]["state"] = "proposed"
        with self.assertRaises(ValueError):
            profile_check.validate(data, *args)

    def test_metadata_and_title(self):
        synthetic_opc(self.deck)
        result = json.loads(self.cli("deck_check", self.deck, "--strict", "--source", self.deck, "--pairs", "1:1"))
        self.assertEqual(result["package_parts"]["embeddings"], 1)
        self.assertEqual(result["slides"][0]["title"], "模拟")
        self.assertTrue(result["pairs"][0]["xml_byte_equal"]["master"])

    def test_broken_links(self):
        synthetic_opc(self.deck, missing=True)
        self.cli("deck_check", self.deck, "--strict", ok=False)
        self.cli("delivery_check", self.deck, ok=False)

    def test_corrupt_input(self):
        self.deck.write_bytes(b"broken")
        self.cli("delivery_check", self.deck, ok=False)

    def test_damage_and_count(self):
        synthetic_opc(self.deck, body="? ? ? ?")
        self.cli("delivery_check", self.deck, ok=False)
        synthetic_opc(self.deck)
        self.cli("delivery_check", self.deck, "--expected-pages", 2, ok=False)
        self.cli("delivery_check", self.deck, "--expect-text", "缺少", ok=False)

    def test_round_trip(self):
        before = self.path / "before.pptx"
        synthetic_opc(before)
        synthetic_opc(self.deck, embedded=False)
        out = self.cli("delivery_check", self.deck, "--baseline", before, ok=False)
        self.assertIn("embeddings decreased", out)

    def test_requires_visual_review(self):
        synthetic_opc(self.deck)
        out = json.loads(self.cli("delivery_check", self.deck, "--expected-pages", 1, "--expect-text", "模拟"))
        self.assertEqual(out["status"], "needs_visual_review")
        self.assertFalse(out["presentation_app_tested"])

    @unittest.skipUnless(all(shutil.which(t) for t in ("pdfinfo", "pdftotext", "pdffonts", "pdftoppm")), "Needs Poppler")
    def test_question_marks_pdf(self):
        path = self.path / "demo.pdf"
        synthetic_pdf(path, b"? ? ? ? ? ?")
        result = json.loads(self.cli("delivery_check", "--pdf", path, ok=False))
        self.assertTrue(any("question marks" in item for item in result["issues"]))
        self.assertEqual(result["pdf"]["rendered"], 1)


if __name__ == "__main__":
    unittest.main()
