import json,hashlib,shutil,os
from pathlib import Path
P=Path('private/p3'); C=P/'canonical/p3-b8b76404f1'; S=P/'cohort_p3_5'
H=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
J=lambda p:[json.loads(l) for l in open(p)]
pilot=J(S/'bilingual_pilot.jsonl'); ids={x['canonical_document_id'] for x in pilot}
pd=H(S/'bilingual_pilot.jsonl'); A=P/'archive'/f'p3_5-{pd[:12]}'
if A.exists(): raise SystemExit(f'{A} exists; never overwritten')
(A/'images').mkdir(parents=True)
for f in ['bilingual_pilot.jsonl','requests.jsonl','vi_cohort.jsonl','vi_symbol_only_auxiliary.jsonl','vi_excluded.jsonl','receipts.jsonl','adjudications.json','overrides.json','summary.json','overlap_rescreen.jsonl','overlap_rescreen.summary.json','round2_claims.json']:
    shutil.copy2(S/f,A/f)
shutil.copytree(S/'en_snapshot',A/'en_snapshot')
docs={d['canonical_document_id']:d for d in J(C/'documents.jsonl')}
for i in sorted(ids):
    d=docs[i]; t=A/d['image_path']; shutil.copy2(C/d['image_path'],t)
    assert H(t)==d['file_sha256'],i
open(A/'documents.jsonl','w').writelines(json.dumps(docs[i],ensure_ascii=False,sort_keys=True)+'\n' for i in sorted(ids))
(A/'gold').mkdir()
for k in ('ocr','kie','vqa'):
    en={x['canonical_document_id'] for x in pilot if x['language']=='en'}
    open(A/'gold'/f'en_{k}.jsonl','w').writelines(l for l in open(C/'annotations'/f'{k}.jsonl') if json.loads(l)['canonical_document_id'] in en)
ov=json.load(open(P/'isolation/p3-b8b76404f1/lineage_overlay.json'))
json.dump({i:ov[i] for i in sorted(ids)},open(A/'lineage_overlay.json','w'),sort_keys=True)
# originals of historical versions and human decisions: digests only, files stay in place
hist={str(p):H(p) for d in ('annotations',) for p in sorted((P/d).rglob('*.jsonl'))+sorted((P/d).rglob('p3_4_review_decisions.json'))}
files={str(p.relative_to(A)):H(p) for p in sorted(A.rglob('*')) if p.is_file()}
man={'population':'p3_5_bilingual_candidate','population_sha256':pd,'instances':len(pilot),'documents':len(ids),'files':files,'historical_annotation_digests':hist}
json.dump(man,open(A/'ARCHIVE_MANIFEST.json','w'),indent=1,sort_keys=True)
for p in A.rglob('*'):
    if p.is_file(): os.chmod(p,0o444)
print(A,len(files),'files; population',pd,'; archive manifest',H(A/'ARCHIVE_MANIFEST.json'))
I=P/'p3_6/inputs'; I.mkdir(parents=True,exist_ok=True)
for f in (C/'documents.jsonl',C/'annotations/ocr.jsonl',C/'annotations/kie.jsonl',C/'annotations/vqa.jsonl',P/'isolation/p3-b8b76404f1/lineage_overlay.json',P/'isolation/p3-b8b76404f1/internal_pairs.json'):
    shutil.copy2(f,I/f.name)
print('inputs',{p.name:H(p)[:12] for p in sorted(I.iterdir())})
