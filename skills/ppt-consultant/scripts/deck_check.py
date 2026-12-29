"""Read-only PPTX inventory and conservative template comparison, using the standard library.
Produces hints for human review, not a verdict. It follows no external references.
"""
import argparse
import json
import posixpath as pp
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree as E
from zipfile import BadZipFile, ZipFile

PRESENT = 'ppt/presentation.xml'
MARK = re.compile(r'(?:单击此处编辑|在此处输入|点击添加|请在这里输入|此处键入|lorem ipsum|click to add)',re.I)
ROLE = {'sp':'shape','cxnSp':'connector','pic':'picture','graphicFrame':'graphic','grpSp':'group'}

def local(q):
    return q.rsplit('}',1)[-1]

def text(node):
    return ' '.join(''.join(t.text or '' for t in paragraph.findall('.//{*}t'))
                    for paragraph in node.findall('.//{*}p')).strip()

def relfile(path):
    return pp.join(pp.dirname(path),'_rels',pp.basename(path)+'.rels')

def nums(spec,total):
    if not spec:
        return list(range(1,total+1))
    result=[]
    for chunk in spec.split(','):
        if not re.fullmatch(r'\d+(-\d+)?',chunk):
            raise ValueError('Use --slides 1,3-5')
        pair=list(map(int,chunk.split('-')))
        if not 1<=pair[0]<=pair[-1]<=total:
            raise ValueError(f'Invalid range {chunk} for {total} pages')
        result.extend(range(pair[0],pair[-1]+1))
    return list(dict.fromkeys(result))

class Deck:
    def __init__(self,z):
        self.z=z
        self.names=set(z.namelist())
        if len(self.names)!=len(z.infolist()):
            raise ValueError('Duplicate package entries')
        if len(self.names)>30000 or sum(x.file_size for x in z.infolist())>1024**3:
            raise ValueError('Package exceeds inspection budget')
        self.read_total=0
        root=self.xml(PRESENT)
        self.size=tuple(int(root.find('{*}sldSz').get(k)) for k in ('cx','cy'))
        rr=self.rels(PRESENT)
        self.pages=[]
        for it in root.findall('./{*}sldIdLst/{*}sldId'):
            rid=next((v for k,v in it.attrib.items() if k.endswith('}id')),None)
            if rid not in rr or rr[rid][0]!='slide':
                raise ValueError('Invalid or missing slide relationship')
            self.pages.append(rr[rid][1])
        if not self.pages:
            raise ValueError('No slides found')

    @lru_cache(maxsize=96)
    def xml(self,path):
        size=self.z.getinfo(path).file_size
        self.read_total+=size
        if size>32*1024*1024 or self.read_total>384*1024*1024:
            raise ValueError('XML size limit reached. Inspect a smaller range or use a presentation editor.')
        raw=self.z.read(path)
        upper=raw.replace(b'\0',b'').upper()
        if b'<!DOCTYPE' in upper or b'<!ENTITY' in upper:
            raise ValueError('Unsupported XML declaration')
        return E.fromstring(raw)

    @lru_cache(maxsize=256)
    def rels(self,path):
        filename=relfile(path)
        if filename not in self.names:
            return {}
        out={}
        for item in self.xml(filename):
            target=unquote(item.get('Target','').split('#')[0])
            external=item.get('TargetMode')=='External'
            if not external:
                target=pp.normpath(pp.join(pp.dirname(path),target)).lstrip('/')
            out[item.get('Id')]=(item.get('Type','').split('/')[-1],None if external else target)
        return out

    def layers(self,n):
        parts=[self.pages[n-1]]
        for kind in ('slideLayout','slideMaster','theme'):
            path=next((p for k,p in self.rels(parts[-1]).values() if k==kind and p in self.names),None)
            if path is None:
                break
            parts.append(path)
        return parts

    def describe(self,n):
        path=self.pages[n-1];slide=self.xml(path);layers=self.layers(n)
        tree=slide.find('./{*}cSld/{*}spTree')
        if tree is None:
            raise ValueError(f'No shape tree on slide {n}')
        counts=Counter();outside=[];titles=[];named=[];prompts=[];first=''
        for obj in tree.iter():
            kind=local(obj.tag)
            if kind not in ROLE:
                continue
            what=ROLE[kind]
            if kind=='graphicFrame':
                if obj.find('.//{*}tbl') is not None:what='table'
                elif obj.find('.//{*}chart') is not None:what='chart'
            counts[what]+=1
            if kind=='grpSp':continue
            txt=text(obj)
            nv=obj.find('./*/{*}cNvPr')
            ident=nv.get('id') if nv is not None else '?'
            if txt and not first:first=txt[:100]
            ph=obj.find('./*/{*}nvPr/{*}ph')
            if ph is not None and ph.get('type') in ('title','ctrTitle'):
                titles.append(txt[:120])
            elif txt and nv is not None and re.fullmatch(r'(?:Title|标题)(?: *[0-9]+)?',nv.get('name',''),re.I):
                named.append(txt[:120])
            if MARK.search(txt):
                prompts.append(ident)
        # Only explicit, unrotated, top-level coordinates. Decorative bleed is legitimate.
        for o in tree:
            if local(o.tag) not in ROLE:continue
            tr=o.find('./{*}spPr/{*}xfrm')
            if tr is None:tr=o.find('./{*}xfrm')
            if tr is None or tr.get('rot','0')!='0':continue
            xy,sz=tr.find('{*}off'),tr.find('{*}ext')
            if xy is None or sz is None:continue
            if any(int(xy.get(ax))< -9525 or int(xy.get(ax))+int(sz.get('c'+ax))>limit+9525 for ax,limit in zip(('x','y'),self.size)):
                nv=o.find('./*/{*}cNvPr')
                outside.append(nv.get('id') if nv is not None else '?')
        layout=''
        if len(layers)>1:
            c=self.xml(layers[1]).find('{*}cSld')
            layout=c.get('name','') if c is not None else ''
        typ=[k for k,p in self.rels(path).values()]
        return dict(page=n,hidden=slide.get('show','1') in ('0','false'),title=' '.join(titles or named) or None,
                    title_source='placeholder' if titles else ('object_name' if named else None),
                    first_text_if_untitled=first if not (titles or named) else None,layout=layout,
                    inheritance=layers[1:],objects=dict(counts),prompt_candidates=prompts,
                    outside_candidates=outside,notes='notesSlide' in typ,comments='comments' in typ)

    def strict_check(self,report):
        """Check integrity and internal links. Does not run a slide renderer."""
        if report['missing_relationship_files']:
            raise ValueError('Missing relationship target in '+report['missing_relationship_files'][0])
        if self.z.testzip() is not None:
            raise ValueError('Bad package CRC')
        if local(self.xml('[Content_Types].xml').tag)!='Types' or local(self.xml(PRESENT).tag)!='presentation':
            raise ValueError('Invalid content types or presentation')
        if not any(el.get('Type','').endswith('/officeDocument') and el.get('Target','').lstrip('/')==PRESENT
                   for el in self.xml('_rels/.rels')):
            raise ValueError('No root presentation relationship')
        if len(set(self.pages))!=len(self.pages) or min(self.size)<=0:
            raise ValueError('Duplicate slides or invalid canvas')
        for path in self.names:
            if path.endswith(('.xml','.rels')):
                tree=self.xml(path)
                if path.endswith('.rels'):
                    ids=[item.get('Id') for item in tree]
                    if None in ids or len(set(ids))!=len(ids) or any(not e.get('Target') for e in tree):
                        raise ValueError('Invalid relationships in '+path)
        for path in [PRESENT]+self.pages:
            ids=self.rels(path)
            for el in self.xml(path).iter():
                for attr,val in el.attrib.items():
                    if '/relationships}' in attr and val and val not in ids:
                        raise ValueError('Unresolved object reference in '+path)
        for n,path in enumerate(self.pages,1):
            if local(self.xml(path).tag)!='sld' or len(self.layers(n))<3:
                raise ValueError(f'Missing slide, layout or master on page {n}')

    def summary(self,spec):
        pages=nums(spec,len(self.pages));external=0;missing=[]
        embedded={n for n in self.names if '/embeddings/' in n and not n.endswith('/') and '/_rels/' not in n}
        for name in sorted(self.names):
            if not name.endswith('.rels'):continue
            root=pp.dirname(pp.dirname(name))
            for el in self.xml(name):
                if el.get('TargetMode')=='External':
                    external+=1
                    continue
                target=unquote(el.get('Target','').split('#')[0])
                full=pp.normpath(pp.join(root,target)).lstrip('/')
                if target and full not in self.names:
                    missing.append(name)
                if full in self.names and el.get('Type','').endswith(('/package','/oleObject')):
                    embedded.add(full)
        return dict(slide_count=len(self.pages),size_emu=self.size,external_links=external,
                    missing_relationship_files=sorted(set(missing)),
                    package_parts={x:len(embedded) if x=='embeddings' else sum(n.startswith('ppt/'+x+'/') and '/_rels/' not in n and not n.endswith('/') for n in self.names)
                                   for x in ['embeddings','comments','notesSlides','fonts']},
                    slides=[self.describe(n) for n in pages])

def compare(a,b,pairs):
    results=[]
    for chunk in pairs.split(','):
        if not re.fullmatch(r'\d+:\d+',chunk):
            raise ValueError('Use --pairs output_page:source_page')
        i,j=map(int,chunk.split(':'))
        if not (1<=i<=len(a.pages) and 1<=j<=len(b.pages)):
            raise ValueError('Comparison page out of range')
        u,v=a.layers(i),b.layers(j)
        same={}
        for k,name in enumerate(('layout','master','theme'),1):
            if len(u)<=k or len(v)<=k:
                same[name]=None
            else:
                a.xml(u[k]);b.xml(v[k])
                same[name]=a.z.read(u[k])==b.z.read(v[k])
        results.append(dict(output_page=i,source_page=j,slide_size_equal=a.size==b.size,
                            xml_byte_equal=same,source_layout=b.describe(j)['layout'],
                            source_objects=b.describe(j)['objects'],output_objects=a.describe(i)['objects']))
    return results

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('file',type=Path)
    ap.add_argument('--strict',action='store_true',help='Fail on broken XML, package or slide relationships')
    ap.add_argument('--slides',help='Slide positions in presentation order, e.g. 1,3-5')
    ap.add_argument('--source',type=Path,help='Original template or reference')
    ap.add_argument('--pairs',help='Output:source positions, e.g. 1:67,2:35')
    a=ap.parse_args()
    if bool(a.source)!=bool(a.pairs):ap.error('Use --source and --pairs together.')
    try:
        with ZipFile(a.file) as z:
            cur=Deck(z)
            result=cur.summary(a.slides)
            if a.strict:
                cur.strict_check(result)
                result['structural_check']='passed'
            if a.source:
                with ZipFile(a.source) as z2:
                    result['pairs']=compare(cur,Deck(z2),a.pairs)
        result['scope']='Structural hints only. Compare visible output, fonts, editability and hidden content separately. XML equality excludes relationships and linked media.'
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (BadZipFile,OSError,KeyError,ValueError,E.ParseError,TypeError,AttributeError,RuntimeError) as exc:
        ap.error(str(exc))

if __name__=='__main__':
    main()
