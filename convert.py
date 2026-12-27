#!/usr/bin/env python3
"""Convert the locally saved cn-math-taxonomy snapshot without downloading or executing upstream code."""
import argparse, base64, collections, hashlib, io, json, pathlib, re, tempfile, subprocess, sys, unicodedata, shutil
from xml.etree import ElementTree as ET
ROOT = pathlib.Path(__file__).resolve().parent
SUBJECTS = dict(math='数学',chinese='语文',english='英语',science='科学',morality='道德与法治',coding='编程',ai_literacy='人工智能素养',physics='物理',chemistry='化学',biology='生物',history='历史',geography='地理',politics='思想政治')
DIFFICULTY = dict(basic=1,standard=2,challenge=3,advanced=4)
GRADE = {i: n+'年级' for i,n in enumerate('一二三四五六七八九',1)}
MAX_FILE = 3_500_000
def grade_name(g):
    return GRADE.get(g, f'高中（源级别{g}）')
def clean(s):
    return str(s).strip()
def norm(s):
    return re.sub(r'[\s，。？?！!、；;：:“”"\'（）()]','',s).lower()
def load(p):
    return json.loads(p.read_text(encoding='utf-8'))
def save(p,o):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def image_png(svg):
    if not svg.lstrip().startswith("<"):
        raise ValueError("figure asset not included in public source snapshot")
    # Inline local SVG only; disallow active or externally referenced content.
    if re.search(r'<!|<\s*(?:script|image|foreignObject)\b|@import|\bon\w+\s*=',svg,re.I):
        raise ValueError('unsupported SVG content')
    for ref in re.findall(r'(?:href\s*=\s*["\']([^"\']+)["\']|url\(\s*["\']?([^)"\']+)["\']?\s*\))',svg,re.I):
        if not next(x for x in ref if x).strip().startswith('#'):
            raise ValueError('external SVG reference')
    root=ET.fromstring(svg)
    root.set('color','#111111')
    # Force readable CJK fonts for the diagram, especially default sans-serif labels.
    for node in root.iter():
        if node.tag.rsplit('}',1)[-1] == 'text':
            node.set('font-family','Noto Sans CJK SC, PingFang SC, sans-serif')
    # Use source aspect ratio; keep max dimension within 1200px to cap file size.
    vb=root.get('viewBox','').split()
    try:
        w,h=float(vb[2]),float(vb[3])
    except (IndexError,ValueError):
        def dim(key): return float(re.match(r'[0-9.]+',root.get(key,'640')).group())
        w,h=dim('width'),dim('height')
    if not 0 < w <= 10000 or not 0 < h <= 10000: raise ValueError('invalid SVG size')
    svg_bytes=ET.tostring(root,encoding='utf-8')
    for size in (960,800,640,480,320):
        width,height=max(1,round(size*w/max(w,h))),max(1,round(size*h/max(w,h)))
        if shutil.which('rsvg-convert'):
            data=subprocess.run(['rsvg-convert','--background-color=white','--width',str(width),'--height',str(height)],input=svg_bytes,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,timeout=30).stdout
        else:
            import cairosvg
            from PIL import Image
            raw=cairosvg.svg2png(bytestring=svg_bytes,output_width=width,output_height=height,background_color='#ffffff')
            im=Image.open(io.BytesIO(raw)).convert('RGB')
            buf=io.BytesIO(); im.save(buf,format='PNG',optimize=True)
            data=buf.getvalue()
        # Both decoded and encoded sizes below the documented limit.
        if len(data) <= 350000:
            return 'data:image/png;base64,'+base64.b64encode(data).decode()
    raise ValueError('PNG too large')
def convert(q,t,images,image_cache=None):
    g=t['grade']; subject=SUBJECTS[t.get('subject','math')]; sem=t.get('semester','全')
    category='choice' if q['type']=='choice' else 'written'
    if q.get('figure'):
        if not images: raise ValueError('figure (enable --images)')
        category='illustrated'
    label={'choice':'选择题','written':'填空及主观题','illustrated':'配图题'}[category]
    item={'id':'taxonomy-'+q['id'],'type':'single','q':clean(q['prompt']),'difficulty':DIFFICULTY[q['difficulty']],
          'tip':clean(q.get('explanation','')),'subject':subject,'level':grade_name(g),
          'bank':f'知识图谱·{grade_name(g)}·{subject}·{ {"上":"上册","下":"下册","全":"全册"}.get(sem,sem) }·{label}'}
    if not item['q'] or not q['answer'].strip(): raise ValueError('empty question/answer')
    if q['type']=='choice':
        choices=q['choices']; ix=[i for i,c in enumerate(choices) if c['key']==q['answer']]
        if len(ix)!=1: raise ValueError('ambiguous answer key')
        item.update(a=[clean(c['text']) for c in choices],k=ix[0])
    elif q['type'] in ('numeric','short'):
        answers=[clean(q['answer'])]+[clean(a) for a in q.get('accept',[]) if clean(a)]
        # The source allows comma-separated ordered numeric answers. Preserve order.
        if q['type']=='numeric' and not q.get('single_value',True):
            answers += [a.replace('，',',').replace(' ','') for a in answers]
        item.update(type='text',answers=list(dict.fromkeys(answers)))
    elif q['type']=='self':
        item.update(type='subjective',modelAnswer=clean(q['answer']))
    else: raise ValueError('unknown type')
    if q.get('figure'): item['image']=(image_cache or {}).get(item['id']) or image_png(q['figure'])
    return category,item
def main():
    p=argparse.ArgumentParser();p.add_argument('--grades',nargs='+',type=int,default=None);p.add_argument('--images',action='store_true');p.add_argument('--output',type=pathlib.Path,default=ROOT/'banks');p.add_argument('--reuse-images',type=pathlib.Path,help='Reuse verified PNGs from the exact same upstream revision');a=p.parse_args()
    if a.output.exists() and any(a.output.iterdir()): p.error('output directory must be empty (choose a new --output)')
    topics={t['id']:t for t in load(ROOT/'source-data/topics.json')}
    questions=load(ROOT/'source-data/questions.json')
    revision=(ROOT/'source-data/revision.txt').read_text().strip()
    image_cache={}
    if a.reuse_images:
        old_report=load(a.reuse_images.parent/(a.reuse_images.name+'-report.json'))
        if old_report['source_revision']!=revision: p.error('image cache source revision differs')
        for entry in old_report['files']:
            path=a.reuse_images/entry['file']
            if hashlib.sha256(path.read_bytes()).hexdigest()!=entry['sha256']: p.error('image cache integrity mismatch: '+str(path))
            for item in load(path)['items']:
                if item.get('image'): image_cache[item['id']]=item['image']
    groups=collections.defaultdict(list);skipped=[];counts=collections.Counter();seen=collections.defaultdict(dict)
    ids=set();total=0
    for q in questions:
        t=topics[q['topicId']];g=t['grade']
        if a.grades is not None and g not in a.grades: continue
        total+=1
        try:
            # Keep duplicates within each subject/type out; cross-subject stems are independent.
            subject_code=t.get('subject','math')
            category='illustrated' if q.get('figure') else ('choice' if q['type']=='choice' else 'written')
            key=(g,subject_code,category);stem=norm(clean(q['prompt']))
            if stem in seen[key]:
                raise ValueError('duplicate stem; retained '+seen[key][stem])
            category,item=convert(q,t,a.images,image_cache)
            seen[key][stem]=q['id']
            assert item['id'] not in ids; ids.add(item['id'])
            groups[key].append(item);counts[(g,item['subject'],category)]+=1
        except Exception as e:
            skipped.append({'id':q['id'],'grade':g,'subject':t.get('subject','math'),'reason':str(e),'prompt':q['prompt']})
    manifests=[]
    for (g,subject_code,category),items in sorted(groups.items()):
        label={'choice':'选择题','written':'填空及主观题','illustrated':'配图题'}[category]
        subject=SUBJECTS[subject_code]
        name=f'{grade_name(g)} {subject} {label}'
        # Chunk by bytes to remain under app API 4 MB even with embedded images.
        chunks=[]; chunk=[]; size=0
        for item in items:
            n=len(json.dumps(item,ensure_ascii=False,indent=2).encode())+128
            if chunk and (size+n>MAX_FILE or len(chunk)>=5000):
                chunks.append(chunk);chunk=[];size=0
            chunk.append(item);size+=n
        if chunk: chunks.append(chunk)
        for i,chunk in enumerate(chunks,1):
            fname=f'grade-{g:02}-{subject_code}-{category}'+(f'-{i:02}' if len(chunks)>1 else '')+'.json'
            path=pathlib.Path(f'grade-{g:02}')/subject_code/fname
            bank={'version':2,'name':name+(f' ({i}/{len(chunks)})' if len(chunks)>1 else ''),'subject':subject,'level':grade_name(g),'author':'cn-math-taxonomy contributors (xiaoyang111222) · converted for StudyOnTV','license':'CC BY-NC 4.0','description':f'原始数据： https://github.com/xiaoyang111222/cn-math-taxonomy/tree/{revision}；格式转换，非商业用途。题目为源项目 AI 生成，未经教师审核。','items':chunk}
            save(a.output/path,bank)
            data=(a.output/path).read_bytes();assert len(data)<4_000_000
            manifests.append({'file':str(path),'grade':g,'subject':subject,'subject_code':subject_code,'category':category,'count':len(chunk),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
    report={'source_revision':revision,'source_question_count':total,'converted':len(ids),'skipped':len(skipped),'counts':[{'grade':g,'subject':s,'category':c,'count':n} for (g,s,c),n in sorted(counts.items())],'files':manifests,'skipped_questions':skipped}
    assert total==len(ids)+len(skipped)
    save(a.output.parent/(a.output.name+'-report.json'),report)
    print(f'Converted {len(ids)} / {total} questions into {len(manifests)} files; skipped {len(skipped)}.')
if __name__=='__main__':main()
