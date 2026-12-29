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

from .common import read_json, read_jsonl as _rj, atomic_write_text, sub, write_jsonl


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
<select id=fq><option value="">queue: all documents</option></select>
<div><button id=prev>Prev</button> <span id=page></span> <button id=next>Next</button></div>
<div id=cnt></div><div id=list></div><hr><button id=exp>Export decisions</button>
<input type=file id=imp><div id=audit></div></div>
<div id=r>Select a document.</div>
<script src=index.js></script><script>
const D=window.INDEX, K='p3_review_decisions_v1', A='p3_review_audit_v1';
let page=0;const SIZE=100;let dec=JSON.parse(localStorage.getItem(K)||'{}'), audit=JSON.parse(localStorage.getItem(A)||'[]'), cur=null, shown=[];
const DIM=['license','privacy','language','annotation','evidence','lineage','duplicate','task_eligibility'];
const $=id=>document.getElementById(id);
function opts(id,key){[...new Set(D.docs.map(d=>d[key]))].sort().forEach(v=>{const o=document.createElement('option');o.textContent=v;$(id).appendChild(o)})}
opts('fs','source');opts('fd','domain');opts('fr','role');
Object.entries(D.queues||{}).forEach(([k,v])=>{const o=document.createElement('option');o.value=k;o.textContent=k+' ('+v.length+')';$('fq').appendChild(o)});
function flt(reset=true){if(reset)page=0;const k=$('fq').value,Q=k?new Map(D.queues[k].map((id,i)=>[id,i])):null;const s=$('fs').value,d=$('fd').value,l=$('fl').value,r=$('fr').value,q=$('q').value.toLowerCase();
 shown=D.docs.filter(x=>(!s||x.source==s)&&(!d||x.domain==d)&&(!l||x.language==l)&&(!r||x.role==r)&&(!q||x.id.includes(q)||x.family.toLowerCase().includes(q))&&(!Q||Q.has(x.id)));
 if(Q)shown.sort((a,b)=>Q.get(a.id)-Q.get(b.id));
 const pages=Math.max(1,Math.ceil(shown.length/SIZE));page=Math.min(Math.max(page,0),pages-1);$('page').textContent='page '+(page+1)+' / '+pages;
 $('cnt').textContent=shown.length+' documents';const L=$('list');L.innerHTML='';
 shown.slice(page*SIZE,(page+1)*SIZE).forEach(x=>{const e=document.createElement('div');e.className='it'+(dec[x.id]?' sel':'');e.textContent=x.id+' · '+x.language+' · '+x.domain;e.onclick=()=>load(x.id);L.appendChild(e)});}
['fs','fd','fl','fr','fq'].forEach(i=>$(i).onchange=()=>flt());$('q').oninput=()=>flt();
$('prev').onclick=()=>{page--;flt(false)};$('next').onclick=()=>{page++;flt(false)};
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
 h+='<br><b>quarantined annotations</b><br>'+((x.quarantined||[]).map(b=>b.task+': '+esc(b.reason)+' '+esc(b.row.question_original||'')+' '+esc((b.row.answers_original||[]).join(' | '))).join('<br>')||'none');
 h+='<br><b>external evidence</b>'+((x.external||[]).map(e=>'<div data-ref="'+esc(e.label)+'">'+esc(e.label)+' L'+e.level+' '+esc(JSON.stringify(e.signals))+
  e.examples.filter(m=>m.uri).map(m=>'<br><img src="'+m.uri+'" style="max-width:360px;border:1px solid #999">').join('')+
  '<br>verdict <select data-v="'+esc(e.label)+'"><option></option><option>distinct</option><option>derived</option><option>same_source</option></select></div>').join('')||' none');
 h+='<br><b>duplicate pairs</b><br>'+((x.pairs||[]).map(p=>'<a href="#" onclick="load(\''+p.other+'\');return false">'+p.other+'</a> '+p.relation+' '+JSON.stringify(p.hash||{})).join('<br>')||'none');
 h+='<hr>'+DIM.map(k=>'<label>'+k+' <select data-k="'+k+'"><option></option><option>accept</option><option>reject</option><option>unresolved</option><option>needs_owner</option></select></label>').join('')+
  '<label>correction proposal / note<textarea id=note rows=3 cols=40></textarea></label>';
 $('side').innerHTML=h;const cd=dec[id]||{};
 document.querySelectorAll('select[data-k]').forEach(s=>{s.value=cd[s.dataset.k]||'';s.onchange=()=>save(id)});document.querySelectorAll('select[data-v]').forEach(s=>{s.value=(cd.verdicts||{})[s.dataset.v]||'';s.onchange=()=>save(id)});$('note').value=cd.note||'';$('note').onchange=()=>save(id)}
function esc(s){return String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]))}
function save(id){const o={};document.querySelectorAll('select[data-k]').forEach(s=>{if(s.value)o[s.dataset.k]=s.value});o.note=$('note').value;o.verdicts={};document.querySelectorAll('select[data-v]').forEach(s=>{if(s.value)o.verdicts[s.dataset.v]=s.value});
 dec[id]=o;audit.push({t:new Date().toISOString(),id,o});localStorage.setItem(K,JSON.stringify(dec));localStorage.setItem(A,JSON.stringify(audit));$('audit').textContent=audit.length+' audit entries'}
$('exp').onclick=()=>{const b=new Blob([JSON.stringify({schema:'p3_review_decisions_v1',build:D.build,decisions:dec,audit},null,2)]);const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='p3_decisions.json';a.click()};
$('imp').onchange=async e=>{const o=JSON.parse(await e.target.files[0].text());dec=Object.assign({},dec,o.decisions||{});const seen=new Set(audit.map(a=>a.t+a.id));audit=audit.concat((o.audit||[]).filter(a=>!seen.has(a.t+a.id)));localStorage.setItem(K,JSON.stringify(dec));localStorage.setItem(A,JSON.stringify(audit));flt()};
flt();</script>"""


def apply_ledger(external: dict, ledger: list[dict]) -> None:
    """Show the adjudication outcome: unresolved suspects stay L2 with up to six reference images; resolved
    ones take their final level so they leave the queue."""
    for e in ledger:
        rows = external.setdefault(e["canonical_document_id"], [])
        row = next((r for r in rows if r["label"] == e["reference_label"]), None)
        if row is None:
            row = {"label": e["reference_label"], "signals": e["signals"], "examples": []}
            rows.append(row)
        row["level"] = int(e["final_level"][1])
        if row["level"] == 2:
            row["examples"] = [{"reference": n, "signal": e["origin"],
                                "uri": Path(n).as_uri() if n.startswith("/") else None} for n in e.get("suspects", [])[:6]]


def queues(docs: list[dict], qa: dict, quarantined: list[dict], external: dict) -> dict:
    """Prioritized review queues (document ids, most urgent first)."""
    role = {d["canonical_document_id"]: d.get("role") for d in docs}
    first = lambda ids: sorted(set(ids), key=lambda c: (role.get(c) != "evaluation_candidate", c))
    level = {c: max(e["level"] for e in v) for c, v in external.items()}
    vi = lambda d: d["language"] == "vi"
    return {
        "1_external_suspects": sorted((c for c, n in level.items() if n == 2), key=lambda c: (c.split("-")[0] != "vietfintab", c)),
        "2_vietnamese_candidates": first(d["canonical_document_id"] for d in docs if vi(d) and d.get("role") == "evaluation_candidate"),
        "3_privacy_flags": first(d["canonical_document_id"] for d in docs if d.get("pii_regex_flags")),
        "4_conflicting_qa": first(b["row"]["canonical_document_id"] for b in quarantined if b["task"] == "vqa"),
        "5_invalid_ocr": first(b["row"]["canonical_document_id"] for b in quarantined if b["task"] == "ocr"),
        "6_machine_qa": first(c for c, qs in qa.items() if any(q["provenance"] == "machine_candidate_unverified" for q in qs)),
        "7_missing_evidence": first(c for c, qs in qa.items() if any((q.get("evidence") or {}).get("status") != "available" for q in qs)),
    }


def import_decisions(export: Path, out: Path, reviewer: str) -> int:
    """Turn a console export into external_adjudications.jsonl (read by run_isolation)."""
    data = read_json(export)
    if data.get("schema") != "p3_review_decisions_v1" or not reviewer.strip():
        raise ValueError("not a P3 decision export, or reviewer missing")
    rows = [{"canonical_document_id": cid, "reference_label": label, "verdict": v, "reviewer": reviewer}
            for cid, d in sorted(data["decisions"].items()) for label, v in sorted(d.get("verdicts", {}).items())
            if v in ("distinct", "derived", "same_source")]
    write_jsonl(out, rows)
    return len(rows)


def generate(build: Path, out: Path, pairs_limit: int = 20, iso_dir: Path | None = None) -> dict:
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
    iso_dir = Path(iso_dir) if iso_dir else sub("isolation") / build.name
    overlay = read_json(iso_dir / "lineage_overlay.json") if (iso_dir / "lineage_overlay.json").exists() else {}
    external = {}
    for r in read_jsonl(iso_dir / "evidence.jsonl"):
        if r["level"] >= 1 and r["reference_label"] != "P1":
            ex = [dict(m, uri=Path(m["reference"]).as_uri() if m["reference"].startswith("/") else None) for m in r["examples"]]
            external.setdefault(r["canonical_document_id"], []).append(
                {"label": r["reference_label"], "level": r["level"], "signals": r["signals"], "examples": ex})
    ledger = iso_dir / "adjudication_ledger.jsonl"
    if ledger.exists():
        apply_ledger(external, read_jsonl(ledger))
    quarantined = read_jsonl(build / "annotations/quarantined.jsonl")
    bad_by = {}
    for b in quarantined:
        bad_by.setdefault(b["row"]["canonical_document_id"], []).append(b)
    for d in docs:
        d.update({k: v for k, v in overlay.get(d["canonical_document_id"], {}).items() if k in ("lineage_status", "role")})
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
                  "qa": qa.get(cid, []), "pairs": pairs.get(cid, [])[:pairs_limit],
                  "quarantined": bad_by.get(cid, []), "external": external.get(cid, [])}
        atomic_write_text(out / "d" / f"{cid}.js", "window.__doc(%s,%s);" % (json.dumps(cid), json.dumps(detail, ensure_ascii=False)))
    atomic_write_text(out / "index.js", "window.INDEX=" + json.dumps({"build": build.name, "docs": index, "queues": queues(docs, qa, quarantined, external)}, ensure_ascii=False) + ";")
    atomic_write_text(out / "index.html", HTML)
    return {"documents": len(docs), "out": str(out)}
