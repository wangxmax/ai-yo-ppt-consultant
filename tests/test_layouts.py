"""Offline acceptance checks for the included catalog, project overrides and brief form."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(os.environ.get("SKILL_DIR", Path(__file__).resolve().parents[1] / "skills" / "ppt-consultant"))


class LayoutTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)

    def call(self, *args, exit_code=0, script="find_layout.py"):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / script), *map(str, args)],
            cwd=self.work, capture_output=True, text=True, encoding="utf-8", timeout=15,
            env={**os.environ, "PYTHONUTF8": "1"},
        )
        self.assertEqual(result.returncode, exit_code, result.stdout + result.stderr)
        return result.stdout, result.stderr

    def test_install_and_reference_paths(self):
        self.assertIn("45 条布局", self.call("--check")[0])
        for page in ROOT.rglob("*.md"):
            for href in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8")):
                if "://" not in href and not href.startswith("#"):
                    target = (page.parent / href.split("#")[0]).resolve()
                    self.assertTrue(target.is_relative_to(ROOT.resolve()) and target.is_file(), (page, href))

    def test_relations_have_distinct_first_choices(self):
        queries = {
            "服务深度": "EXT-001", "按需选服务": "EXT-003", "组织位置": "EXT-004",
            "人机分工": "L26", "定向退回": "EXT-007", "共同支撑": "L04",
            "正误对照": "L35", "先筛门槛，再排序": "EXT-008", "分母不同": "EXT-009",
        }
        for question, expected in queries.items():
            with self.subTest(query=question):
                result = self.call(question)[0].strip()
                self.assertEqual(result.split()[0], expected)
                self.assertLessEqual(result.count("命中“"), 2)
        self.assertIn("未命中", self.call("没有先后顺序")[0])

    def test_independent_upgrade_and_missing_table(self):
        outside = self.work / "新版布局库"
        shutil.copytree(ROOT / "resources/catalog", outside / "catalog")
        more = outside / "catalog/extra.md"
        line = "| EXT-010 | 演示 | 并列 | 更新验证 | 验证 | 并列 | 有顺序时 | 表格 |\n"
        with more.open("a", encoding="utf-8") as f:
            f.write("\n" + line)
        self.assertIn("EXT-010", self.call("更新验证", "--library", outside)[0])
        self.assertIn("未命中", self.call("更新验证")[0])
        more.unlink()
        text, warning = self.call("按需选服务", "--library", outside)
        self.assertIn("EXT-003", text)
        self.assertIn("回到随附库", warning)
        self.call("--check", "--library", outside, exit_code=2)

    def test_project_scoped_selection_and_duplicate_id(self):
        project = self.work / "项目专用"
        project.mkdir()
        row = "| MY-001 | 分工清单 | 职责 | 人机分工 | 复核 | 对照 | 仅一人时 | 表格 |\n"
        path = project / "my.md"
        path.write_text(row, encoding="utf-8")
        out = self.call("人机分工", "--custom", project)[0]
        self.assertLess(out.index("MY-001"), out.index("L26"))
        self.assertNotIn("MY-001", self.call("人机分工")[0])
        path.write_text(row * 2, encoding="utf-8")
        out, err = self.call("人机分工", "--custom", project)
        self.assertIn("重复", err)
        self.assertIn("L26", out)
        self.assertNotIn("MY-001", out)
        self.call("--check", "--custom", project, exit_code=2)

    def test_invalid_locations_and_reserved_ids(self):
        self.call("--check", "--custom", ROOT / "references", exit_code=2)
        self.call("--check", "--custom", ".", exit_code=2)
        row = "| EXT-002 | 测试 | 关系 | 检索测试 | 用途 | 画面 | 反例 | 表格 |\n"
        (self.work / "bad.md").write_text(row, encoding="utf-8")
        self.call("--check", "--custom", self.work, exit_code=2)

    def test_prefill_letters_and_missing_materials(self):
        labels = ["仅依据客户材料", "客户材料为主，允许公开补充", "允许独立研究"]
        for code, label in zip("ABC", labels):
            src, dst = self.work / "request.json", self.work / (code + ".html")
            request = {"topic": "月度汇报", "research": code, "gaps": "请提供本期数据"}
            src.write_text(json.dumps(request), encoding="utf-8")
            self.call(src, dst, script="brief.py")
            doc = dst.read_text(encoding="utf-8")
            data = json.loads(re.search(r'id="preset">(.*?)</script>', doc).group(1))
            self.assertEqual(data, dict(request, research=label))
