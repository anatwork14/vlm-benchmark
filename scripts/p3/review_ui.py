"""Private, static review console for a canonical P3 build (no server, no network, no external JS).

Output (git-ignored, private): <out>/index.html, <out>/index.js (document list), <out>/d/<id>.js (lazy detail).
Decision dimensions: license, privacy/PII, language, annotation, evidence, lineage, duplicate adjudication,
correction proposals. Decisions persist in localStorage, with an append-only audit log, and are exported to /
imported from JSON (default location private/p3/review/decisions/). Decisions never mutate the build.
Raw document content must never be published: do not host or upload this directory.
"""
from __future__ import annotations

import json
from pathlib import Path

from .common import read_json, read_jsonl as _rj, atomic_write_text


def read_jsonl(p):
    return _rj(p) if Path(p).exists() else []

HTML = r"""<!doctype html><meta charset=utf-8><title>P3 private review</title>
<style>body{font:14px system-ui;margin:0;display:grid;grid-template-columns:340px 1fr;height:100vh}
#l{overflow:auto;border-right:1px solid #ccc;padding:8px}#r{overflow:auto;padding:12px}
.it{padding:4px;cursor:pointer;border-bottom:1px solid #eee}.it:hover{background:#eef}.it.sel{background:#dde}
canvas{max-width:100%;border:1px solid #999}label{display:block;margin:4px 0}select,input,textarea{font:inherit}
.warn{color:#a30}.grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}code{background:#f4f4f4}</style>
<div id=l><b>PRIVATE — do not publish</b><br>
<select id=fs><option value="">source: all</option></select><select id=fd><option value="">domain: all</option></select>
<select id=fl><option value="">lang: all</option><option>vi</option><option>en</option></select>
<select id=fr><option value="">role: all</option></select><input id=q placeholder="id/family filter" size=18>
<div id=cnt></div><div id=list></div><hr><button id=exp>Export decisions</button>
<input type=file id=imp><div id=audit></div></div>
<div id=r>Select a document.</div>
<script src=index.js></script><script>
const D=window.INDEX, K='p3_review_decisions_v1', A='p3_review_audit_v1';
let dec=JSON.parse(localStorage.getItem(K)||'{}'), audit=JSON.parse(localStorage.getItem(A)||'[]'), cur=null, shown=[];
const DIM=['license','privacy','language','annotation','evidence','lineage','duplicate','task_eligibility'];
const $=id=>document.getElementById(id);
function opts(id,key){[...new Set(D.docs.map(d=>d[key]))].sort().forEach(v=>{const o=document.createElement('option');o.textContent=v;$(id).appendChild(o)})}
opts('fs','source');opts('fd','domain');opts('fr','role');
function flt(){const s=$('fs').value,d=$('fd').value,l=$('fl').value,r=$('fr').value,q=$('q').value.toLowerCase();
 shown=D.docs.filter(x=>(!s||x.source==s)&&(!d||x.domain==d)&&(!l||x.language==l)&&(!r||x.role==r)&&(!q||x.id.includes(q)||x.family.toLowerCase().includes(q)));
 $('cnt').textContent=shown.length+' documents';const L=$('list');L.innerHTML='';
 shown.slice(0,500).forEach(x=>{const e=document.createElement('div');e.className='it'+(dec[x.id]?' sel':'');e.textContent=x.id+' · '+x.language+' · '+x.domain;e.onclick=()=>load(x.id);L.appendChild(e)});}
['fs','fd','fl','fr'].forEach(i=>$(i).onchange=flt);$('q').oninput=flt;
window.__doc=(id,o)=>{window.DOCS=window.DOCS||{};window.DOCS[id]=o;if(cur==id)render(id)};
function load(id){cur=id;if(window.DOCS&&DOCS[id])return render(id);const s=document.createElement('script');s.src='d/'+id+'.js';document.body.appendChild(s)}
function render(id){const x=DOCS[id],m=D.docs.find(d=>d.id==id),R=$('r');
 R.innerHTML='<h3>'+id+'</h3><div class=warn>'+(m.flags.join(', ')||'no automatic flags')+'</div>'+
 '<div class=grid><div><canvas id=cv></canvas><label><input type=checkbox id=ov checked> OCR overlay</label></div><div id=side></div></div>';
 const img=new Image();img.onload=()=>{const c=$('cv');c.width=img.width;c.height=img.height;const g=c.getContext('2d');
  const draw=()=>{g.drawImage(img,0,0);if($('ov').checked){g.lineWidth=2;g.strokeStyle='red';(x.ocr||[]).forEach(r=>{if(r.bbox){const b=r.bbox;g.strokeRect(b[0],b[1],b[2]-b[0],b[3]-b[1])}});
   g.strokeStyle='blue';(x.qa||[]).forEach(q=>((q.evidence||{}).regions||[]).forEach(e=>{const b=e.bbox_px;g.strokeRect(b[0],b[1],b[2]-b[0],b[3]-b[1])}))}};
  draw();$('ov').onchange=draw};img.src=x.image;
 let h='<b>meta</b><br>'+['source','role','language','lineage','license','privacy','split'].map(k=>k+': <code>'+m[k]+'</code>').join('<br>');
 h+='<br><b>KIE</b><br>'+((x.kie||[]).map(f=>'<code>'+f.field_name+'</code>='+esc(f.value_original)).join('<br>')||'unavailable');
 h+='<br><b>QA</b><br>'+((x.qa||[]).map(q=>esc(q.question_original)+' → '+esc((q.answers_original||[]).join(' | '))+' ['+q.category+']').join('<br>')||'unavailable');
 h+='<br><b>OCR text</b><pre style="white-space:pre-wrap;max-height:180px;overflow:auto">'+esc((x.ocr||[]).map(r=>r.text_nfc).join('\n'))+'</pre>';
 h+='<br><b>duplicate pairs</b><br>'+((x.pairs||[]).map(p=>'<a href="#" onclick="load(\''+p.other+'\');return false">'+p.other+'</a> '+p.relation+' '+JSON.stringify(p.hash||{})).join('<br>')||'none');
 h+='<hr>'+DIM.map(k=>'<label>'+k+' <select data-k="'+k+'"><option></option><option>accept</option><option>reject</option><option>unresolved</option><option>needs_owner</option></select></label>').join('')+
  '<label>correction proposal / note<textarea id=note rows=3 cols=40></textarea></label>';
 $('side').innerHTML=h;const cd=dec[id]||{};
 document.querySelectorAll('select[data-k]').forEach(s=>{s.value=cd[s.dataset.k]||'';s.onchange=()=>save(id)});$('note').value=cd.note||'';$('note').onchange=()=>save(id)}
function esc(s){return String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]))}
function save(id){const o={};document.querySelectorAll('select[data-k]').forEach(s=>{if(s.value)o[s.dataset.k]=s.value});o.note=$('note').value;
 dec[id]=o;audit.push({t:new Date().toISOString(),id,o});localStorage.setItem(K,JSON.stringify(dec));localStorage.setItem(A,JSON.stringify(audit));$('audit').textContent=audit.length+' audit entries'}
$('exp').onclick=()=>{const b=new Blob([JSON.stringify({schema:'p3_review_decisions_v1',build:D.build,decisions:dec,audit},null,2)]);const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='p3_decisions.json';a.click()};
$('imp').onchange=async e=>{const o=JSON.parse(await e.target.files[0].text());dec=Object.assign({},dec,o.decisions||{});audit=audit.concat(o.audit||[]);localStorage.setItem(K,JSON.stringify(dec));localStorage.setItem(A,JSON.stringify(audit));flt()};
flt();</script>"""


def generate(build: Path, out: Path, pairs_limit: int = 20) -> dict:
    build, out = Path(build).resolve(), Path(out)
    docs = read_jsonl(build / "documents.jsonl")
    ocr = {r["canonical_document_id"]: r for r in read_jsonl(build / "annotations/ocr.jsonl")}
    kie = {r["canonical_document_id"]: r for r in read_jsonl(build / "annotations/kie.jsonl")}
    qa = {}
    for q in read_jsonl(build / "annotations/vqa.jsonl"):
        qa.setdefault(q["canonical_document_id"], []).append(q)
    pairs = {}
    pp = build / "internal_duplicate_pairs.json"
    if pp.exists():
        for p in read_json(pp)["pairs"]:
            a, b = p["pair"].split("|")
            pairs.setdefault(a, []).append({"other": b, "relation": p["relation"], "hash": p.get("hash")})
            pairs.setdefault(b, []).append({"other": a, "relation": p["relation"], "hash": p.get("hash")})
    (out / "d").mkdir(parents=True, exist_ok=True)
    index = []
    for d in docs:
        cid = d["canonical_document_id"]
        flags = []
        if d.get("pii_regex_flags"):
            flags.append("pii_regex:" + ",".join(sorted(d["pii_regex_flags"])))
        if d["language_verification"] == "unverified":
            flags.append("language_unverified")
        if pairs.get(cid):
            flags.append("duplicate_candidates:%d" % len(pairs[cid]))
        index.append({"id": cid, "source": d["source_dataset"], "domain": d["domain"], "language": d["language"],
                      "role": d["role"], "family": d["document_family_id"], "lineage": d["lineage_status"],
                      "license": d["license_status"], "privacy": d["privacy_status"],
                      "split": d["original_split"], "flags": flags})
        detail = {"image": (build / d["image_path"]).as_uri(),
                  "ocr": ocr.get(cid, {}).get("regions", []), "kie": kie.get(cid, {}).get("fields", []),
                  "qa": qa.get(cid, []), "pairs": pairs.get(cid, [])[:pairs_limit]}
        atomic_write_text(out / "d" / f"{cid}.js", "window.__doc(%s,%s);" % (json.dumps(cid), json.dumps(detail, ensure_ascii=False)))
    atomic_write_text(out / "index.js", "window.INDEX=" + json.dumps({"build": build.name, "docs": index}, ensure_ascii=False) + ";")
    atomic_write_text(out / "index.html", HTML)
    return {"documents": len(docs), "out": str(out)}
