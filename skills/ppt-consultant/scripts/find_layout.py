"""只读官方表及显式指定的单个项目表目录。Python 3.8+，仅用标准库。"""
import argparse
from pathlib import Path
import re
import sys
import unicodedata

INSTALL = Path(__file__).resolve().parents[1]
ROOT = INSTALL / 'resources'
COLUMNS = "编号 名称 关系 检索词 适用任务 画面安排 何时不用 PPT原生做法".split()


def clean(s):
    s = unicodedata.normalize('NFKC', s).casefold()
    return re.sub(r'[\W_]+', '', s)


def read_catalog(root, *, project=False):
    if root.is_symlink():
        raise ValueError('目录不可为符号链接。')
    folder = root if project else root / "catalog"
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError('目录不可读或为符号链接。')
    seen = {}
    for path in sorted(folder.glob("*.md")):
        if path.is_symlink() or not path.is_file():
            raise ValueError('只允许普通表文件 ' + path.name)
        if path.stat().st_size > 2_000_000:
            raise ValueError('请拆分超过 2 MB 的表 ' + path.name)
        for n, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
            if not line.strip().startswith('|'):
                continue
            row = [x.strip() for x in line.strip().strip('|').split('|')]
            if [x.replace(' ', '') for x in row] == COLUMNS or all(re.fullmatch('[:-]+',x) for x in row):
                continue
            loc = ('项目库/' if project else '官方库/') + f'{path.name} 第 {n} 行'
            if len(row) != 8 or any(not x for x in row):
                raise ValueError(f'{loc} 应为八个非空字段。')
            code = row[0]
            if not re.fullmatch(r'(?:L\d{2}|[A-Z][A-Z0-9]{1,11}-\d{3,6})', code):
                raise ValueError(f'{loc} 的编号无效，建议用 MY-001 这样的编号。')
            if project and re.fullmatch('L[0-9]{2}|EXT-[0-9]+',code):
                raise ValueError(f'{loc} 请用 MY-001 等独立编号，不占用官方编号。')
            if code in seen:
                raise ValueError(f'{loc} 与 {seen[code][1]} 的编号 {code} 重复。')
            if not any(len(clean(x)) >= 2 for x in row[3].split('、')):
                raise ValueError(f'{loc} 至少需要一个有意义的检索词。')
            seen[code] = row, loc
    if not seen:
        raise ValueError('未找到布局记录。')
    if not project:
        required = {f'L{i:02d}' for i in range(1, 37)} | {f'EXT-{i:03d}' for i in range(1, 10)}
        if not required.issubset(seen):
            raise ValueError('官方包不完整，需要包含基础及增补表。')
    return seen


def candidates(catalog, query):
    # 去除带明确否定的短语，避免把“没有先后顺序”误判为流程。
    # 此处只减少机械误命中，复杂句仍应由使用者先提炼意图。
    key = clean(re.sub(r'(?:并非|并无|没有|不分|无需|不要|不需要|不是|无)(?:按|用|画成|画|走|做成|遵循)?(?:先后顺序|顺序流程|审批流程|流程图?|时间顺序|递进关系?|阶梯图?)', '', query))
    direct = query.strip().upper()
    if direct in catalog:
        return [(catalog[direct][0], [direct], catalog[direct][1])]
    result = []
    for code, (r, loc) in catalog.items():
        # “门槛+排序”表示两个词必须同时出现，先后不限。
        match = {}
        for phrase in [r[1], *r[3].split('、')]:
            parts = [clean(x) for x in phrase.split('+')]
            if all(len(x) >= 2 and x in key for x in parts):
                match['+'.join(parts)] = set(parts)
        if key and key == clean(r[2]):
            match[key] = {key}
        # 多个条件同时成立时，保留更具体的组合。相同片段只计一次。
        terms = []
        covered = set()
        priority = lambda w: (-len(match[w]), -len(w), w)
        for term in sorted(match, key=priority):
            if all(any(x in y for y in covered) for x in match[term]):
                continue
            terms.append(term)
            covered.update(match[term])
        if terms:
            score = sum(len(x) for x in terms[:3])
            result.append((-max(len(match[t]) for t in terms), -score, code, r, terms, loc))
    ordered = sorted(result)
    # 若同一任务在自有库和通用库都有候选，保留两边各一条供语义复核。
    project = [x for x in ordered if x[-1].startswith('项目库/')]
    official = [x for x in ordered if not x[-1].startswith('项目库/')]
    picks = project[:1] + official[:1] if project and official else ordered[:2]
    return [(r, t, loc) for _, _, _, r, t, loc in picks]


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description='离线筛选最多两个候选布局。选用前检查反例。')
    ap.add_argument("query", nargs="?", help='关系、检索词、布局编号或简短的页面任务')
    ap.add_argument("--check", action="store_true", help='校验目录内各表，统计记录数')
    ap.add_argument('--custom', type=Path, help='本次明确获准的单个项目表目录，仅读取该目录下的 *.md')
    ap.add_argument('--library', type=Path, help='可选，单独授权的官方整包根目录，仅使用其中的 catalog 表')
    args = ap.parse_args()
    if not args.check and not args.query:
        ap.error('请输入页面任务、编号或 --check')
    catalog = {}
    issues = []
    def external(path):
        if not path.is_absolute() or path.is_symlink():
            raise ValueError('请指定获准的绝对目录，不能指向符号链接。')
        real = path.resolve(strict=True)
        if real == INSTALL or INSTALL in real.parents or real in INSTALL.parents:
            raise ValueError('外部库与安装目录需互相独立。')
        return real

    outside = None
    if args.library:
        try:
            outside = external(args.library)
            catalog.update(read_catalog(outside))
        except (ValueError, OSError, RuntimeError) as exc:
            issues.append(f'外部官方库未载入，回到随附库。{exc}')
    if not catalog:
        try:
            catalog.update(read_catalog(ROOT))
        except (ValueError, OSError) as exc:
            issues.append(f'随附库未载入。{exc}')
    if args.custom:
        try:
            custom = external(args.custom)
            if outside and (custom == outside or outside in custom.parents or custom in outside.parents):
                raise ValueError('项目库与外部官方库需互相独立。')
            personal = read_catalog(custom, project=True)
            if set(personal) & set(catalog):
                raise ValueError('编号与官方库重复。')
            catalog.update(personal)
        except (ValueError, OSError, RuntimeError) as exc:
            issues.append(f'项目库未载入。{exc}')
    for issue in issues:
        print(issue, file=sys.stderr)
    if args.check and (issues or not catalog):
        print('校验未通过，忽略发生错误的库。')
        return 2
    if not catalog:
        print('资源库不可用，请改用已有模板、内置布局或按内容设计。')
        return 2
    if args.check:
        print('来源　' + ('外部官方库' if outside else '随附库') + ('及指定项目库' if args.custom else ''))
        count = len({loc.rsplit(' 第 ',1)[0] for _,loc in catalog.values()})
        print(f'校验通过。{count} 份表，共 {len(catalog)} 条布局，字段完整，编号唯一。')
    if args.query:
        hits = candidates(catalog, args.query)
        if not hits:
            print('未命中。请改用关系词、查阅基础布局，或直接按内容设计。')
        for row, terms, loc in hits:
            print(f'\n{row[0]}　{row[1]}（{row[2]}）　命中“{"、".join(terms)}”')
            for label, value in zip(COLUMNS[4:], row[4:]):
                print('  '+label+'　'+value)
            print('  来源　'+loc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
