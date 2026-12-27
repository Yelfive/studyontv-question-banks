#!/usr/bin/env python3
"""Fingerprint and package validated StudyOnTV imports for GitHub Releases."""
import argparse, collections, hashlib, json, pathlib, re, shutil, zipfile, os, subprocess
ROOT=pathlib.Path(__file__).resolve().parent.parent
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def metadata(root=ROOT):
    # Ignore unrelated upstream commits; release once per distinct data+converter content.
    names=['source-data/topics.json','source-data/questions.json','SOURCE-LICENSE.txt',
           'convert.py','validate.py','scripts/release.py','tools/upstream-validate.mjs',
           'tools/validator-revision.txt','requirements.txt']
    parts={n:digest(root/n) for n in names}
    fingerprint=hashlib.sha256(json.dumps(parts,sort_keys=True).encode()).hexdigest()
    revision=(root/'source-data/revision.txt').read_text().strip()
    if not re.fullmatch('[0-9a-f]{40}',revision): raise ValueError('invalid upstream commit')
    converter=os.environ.get('GITHUB_SHA')
    if not converter:
        r=subprocess.run(['git','rev-parse','HEAD'],cwd=root,capture_output=True,text=True)
        converter=r.stdout.strip() if r.returncode==0 else None
    if converter and not re.fullmatch('[0-9a-f]{40}',converter): raise ValueError('invalid converter revision')
    return {'tag':'taxonomy-'+fingerprint[:20], 'fingerprint':fingerprint,'source_revision':revision,'converter_revision':converter,'inputs':parts}
def package(out,root=ROOT):
    meta=metadata(root)
    report=json.loads((root/'banks-report.json').read_text())
    source=json.loads((root/'source-data/questions.json').read_text())
    if report['source_revision']!=meta['source_revision'] or report['source_question_count']!=len(source):
        raise ValueError('report does not cover the current entire snapshot')
    if report['converted']+report['skipped']!=len(source) or report['converted']<.95*len(source):
        raise ValueError('unexpected conversion loss; manual review required')
    allowed=('duplicate stem; retained ','figure asset not included in public source snapshot')
    unexpected=[x for x in report['skipped_questions'] if not x['reason'].startswith(allowed)]
    if unexpected: raise ValueError(f'{len(unexpected)} unexpected conversion errors; first: {unexpected[0]["reason"]}')
    if out.exists() and any(out.iterdir()): raise ValueError('output directory must be empty')
    out.mkdir(parents=True,exist_ok=True)
    groups=collections.defaultdict(list)
    for file in report['files']:
        rel=pathlib.PurePosixPath(file['file']); assert not rel.is_absolute() and '..' not in rel.parts
        path=root/'banks'/str(rel)
        assert digest(path)==file['sha256'] and path.stat().st_size==file['bytes']
        groups[file['grade']].append((file,path))
    revision=meta['source_revision']
    note=(f'# StudyOnTV 题库\\n\\n'
          f'源数据：肖杨（xiaoyang111222）及 cn-math-taxonomy 贡献者，[固定上游提交](https://github.com/xiaoyang111222/cn-math-taxonomy/tree/{revision})。\\n'
          '授权：CC BY-NC 4.0，仅供非商业用途；详见 SOURCE-LICENSE.txt。\\n'
          '修改：StudyOnTV v2 格式转换、按年级/学科/题型分包、难度映射、离线 PNG 配图、剔除重复题干及缺图题。\\n'
          '原题由 AI 生成，未经教师审核；通过结构和源答案映射校验不代表逐题教育审查。\\n')
    # Store provenance inside all downloadable ZIPs.
    note=note.replace('\\n','\n')
    def archive(name, files):
        target=out/name
        with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for file,path in sorted(files,key=lambda p:p[0]['file']):
                z.write(path,'banks/'+file['file'])
            z.write(root/'SOURCE-LICENSE.txt','SOURCE-LICENSE.txt')
            z.writestr('NOTICE.md',note)
            z.writestr('release-manifest.json',json.dumps(meta,ensure_ascii=False,indent=2)+'\n')
        with zipfile.ZipFile(target) as z:
            if z.testzip() is not None: raise ValueError(f'corrupt archive: {name}')
    archive('studyontv-banks-all.zip',[x for g in sorted(groups) for x in groups[g]])
    for grade,files in sorted(groups.items()):
        archive(f'grade-{grade:02}.zip',files)
        # Grade three is Felix's focus; provide individual JSON assets for URL import.
        if grade==3:
            for file,path in files: shutil.copyfile(path,out/path.name)
    shutil.copyfile(root/'banks-report.json',out/'banks-report.json')
    shutil.copyfile(root/'SOURCE-LICENSE.txt',out/'SOURCE-LICENSE.txt')
    meta.update(converted=report['converted'], skipped=report['skipped'],files=len(report['files']))
    (out/'release-manifest.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n')
    lines=[note, f'上游 SHA: `{revision}`',f'转换器 SHA: `{meta["converter_revision"] or "local working tree"}`', f'Build fingerprint: {meta["fingerprint"]}',
           f'转换 {report["converted"]:,} / {report["source_question_count"]:,} 道题（{len(report["files"])} 份 JSON），跳过 {report["skipped"]} 道。','',
           '| 年级（源级别） | 题量 | 下载 |','|---|---:|---|']
    for grade,files in sorted(groups.items()):
        lines.append(f'| {grade:02} | {sum(f["count"] for f,_ in files)} | grade-{grade:02}.zip |')
    lines.extend(['','全部题库：studyontv-banks-all.zip；三年级还提供单独的学科 JSON，可按需导入。','校验文件：SHA256SUMS.txt；完整统计与跳过原因：banks-report.json。'])
    (out/'release-notes.md').write_text('\n'.join(lines)+'\n')
    assets=sorted(p for p in out.iterdir() if p.is_file() and p.name!='release-notes.md')
    (out/'SHA256SUMS.txt').write_text(''.join(f'{digest(p)}  {p.name}\n' for p in assets))
    print(f'Packaged {meta["tag"]}: {meta["converted"]} questions, {len(assets)+1} release assets')
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='command',required=True)
    sub.add_parser('fingerprint')
    x=sub.add_parser('package');x.add_argument('--output',type=pathlib.Path,default=ROOT/'dist')
    a=p.parse_args()
    if a.command=='fingerprint':
        print(json.dumps(metadata()))
    else: package(a.output)
if __name__=='__main__': main()
