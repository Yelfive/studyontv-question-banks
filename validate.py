#!/usr/bin/env python3
"""Verify generated imports and their correspondence to the licensed source."""
import argparse, base64, collections, hashlib, json, pathlib, re, shutil, struct, subprocess, tempfile
from convert import SUBJECTS, ROOT, load, norm, save, clean
def main():
    p=argparse.ArgumentParser();p.add_argument('--bank-dir',type=pathlib.Path,default=ROOT/'banks');a=p.parse_args()
    report=load(a.bank_dir.parent/(a.bank_dir.name+'-report.json'))
    source={q['id']:q for q in load(ROOT/'source-data/questions.json')}
    topics={t['id']:t for t in load(ROOT/'source-data/topics.json')}
    seen=set();counts=collections.Counter();img=0
    with tempfile.TemporaryDirectory() as d:
        tmp=pathlib.Path(d);(tmp/'scripts').mkdir();(tmp/'banks').mkdir()
        shutil.copy(ROOT/'tools/upstream-validate.mjs',tmp/'scripts/validate.mjs')
        for file in report['files']:
            path=a.bank_dir/file['file']; data=path.read_bytes();assert len(data)==file['bytes']<4_000_000
            assert hashlib.sha256(data).hexdigest()==file['sha256']
            bank=load(path);assert len(bank['items'])==file['count']
            stems=set()
            for item in bank['items']:
                q=source[item['id'].removeprefix('taxonomy-')]
                assert item['id'] not in seen;seen.add(item['id'])
                assert topics[q['topicId']]['grade']==file['grade']
                assert SUBJECTS[topics[q['topicId']].get('subject','math')]==file['subject']==bank['subject']==item['subject']
                assert item['q']==clean(q['prompt']) and item['tip']==clean(q.get('explanation',''))
                assert norm(item['q']) not in stems;stems.add(norm(item['q']))
                if item['type']=='single':
                    assert item['a']==[clean(c['text']) for c in q['choices']]
                    assert q['choices'][item['k']]['key']==q['answer']
                elif item['type']=='text': assert clean(q['answer']) in item['answers']
                else: assert item['modelAnswer']==clean(q['answer'])
                if 'image' in item:
                    assert q.get('figure')
                    assert item['image'].startswith('data:image/png;base64,')
                    raw=base64.b64decode(item['image'].split(',',1)[1],validate=True)
                    assert len(raw)<=350000 and raw.startswith(b'\x89PNG\r\n\x1a\n')
                    w,h=struct.unpack('>II',raw[16:24]);assert 0<w<=960 and 0<h<=960
                    img+=1
                    # The app's current docs accept inline PNG, but the public bank
                    # validator still accepts only URLs. Validate image separately.
                    del item['image']
                else: assert not q.get('figure')
                counts[file['grade']]+=1
            save(tmp/'banks'/path.name,bank)
        assert len(seen)==report['converted']
        subprocess.run(['node',str(tmp/'scripts/validate.mjs')],check=True)
    print(f'Validated {len(seen)} question IDs and source answers, {img} embedded PNGs.')
    print('Counts by grade:', dict(sorted(counts.items())))
if __name__=='__main__':main()
