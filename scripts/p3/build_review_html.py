"""Generate a single self-contained private HTML review console for P3.4 human review.

Outputs strictly to private/p3/review/p3_4_human_review_console.html (git-ignored).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path("/home/anbui/projects/vlm-benchmark-p3")
BUILD_DIR = ROOT / "private/p3/canonical/p3-b8b76404f1"
BATCH = sys.argv[1] if len(sys.argv) > 1 else "p3_4"
CAND_DIR = ROOT / f"private/p3/annotations/vi_candidates_{BATCH}"
OUT_HTML = ROOT / f"private/p3/review/{BATCH}_human_review_console.html"
OUT_HTML.parent.mkdir(parents=True, exist_ok=True)

def load_jsonl(p: Path) -> list[dict]:
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]

def main() -> None:
    data = {
        "vi_ocr": load_jsonl(CAND_DIR / "vi_ocr_candidates.jsonl"),
        "vi_kie": load_jsonl(CAND_DIR / "vi_kie_candidates.jsonl"),
        "vi_vqa_answer_only": load_jsonl(CAND_DIR / "vi_vqa_answer_only_candidates.jsonl"),
        "vi_vqa_grounded": load_jsonl(CAND_DIR / "vi_vqa_grounded_candidates.jsonl"),
        "canonical_prefix": str(BUILD_DIR) + "/",
    }
    l2_queue = load_jsonl(ROOT / "private/p3/review/l2_queue_p3-b8b76404f1.jsonl")
    l2_summary = [{"id": r.get("canonical_document_id", ""), "n_refs": len(r.get("references", []))} for r in l2_queue]
    payload_json = json.dumps({"candidates": data, "l2_count": len(l2_queue), "l2_sample": l2_summary[:20]}, ensure_ascii=False)

    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>P3.4 Human Review Console (PRIVATE)</title>
<style>
  body {{ font-family: system-ui, -apple-system, sans-serif; margin: 0; background: #0f172a; color: #e2e8f0; }}
  header {{ background: #1e293b; padding: 16px 24px; border-bottom: 1px solid #334155; display: flex; justify-content: space-between; align-items: center; position: sticky; top: 0; z-index: 10; }}
  h1 {{ margin: 0; font-size: 18px; }}
  .badge {{ background: #b45309; color: #fef3c7; padding: 3px 8px; border-radius: 999px; font-size: 12px; font-weight: 600; }}
  .container {{ max-width: 1200px; margin: 0 auto; padding: 20px 24px; }}
  .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 16px; margin-bottom: 16px; }}
  .tabs {{ display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 16px; }}
  button {{ background: #334155; color: #e2e8f0; border: 1px solid #475569; border-radius: 6px; padding: 8px 12px; cursor: pointer; font-weight: 600; }}
  button.active {{ background: #2563eb; border-color: #3b82f6; }}
  button.accept {{ background: #166534; border-color: #22c55e; }}
  button.edit {{ background: #854d0e; border-color: #eab308; }}
  button.reject {{ background: #991b1b; border-color: #ef4444; }}
  button.ambig {{ background: #4c1d95; border-color: #a855f7; }}
  .btn-export {{ background: #0ea5e9; color: #082f49; border: none; }}
  .protocol li {{ margin-bottom: 6px; line-height: 1.45; }}
  .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; align-items: start; }}
  .img-wrap {{ position: relative; background: #020617; border-radius: 6px; overflow: hidden; border: 1px solid #334155; }}
  .img-wrap img {{ display: block; width: 100%; height: auto; }}
  .img-wrap svg {{ position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }}
  input, textarea {{ width: 100%; box-sizing: border-box; background: #0f172a; color: #e2e8f0; border: 1px solid #475569; border-radius: 6px; padding: 8px; margin-top: 6px; }}
  .status-line {{ font-size: 13px; color: #94a3b8; margin-top: 6px; }}
  .check-row {{ display: flex; gap: 10px; align-items: center; padding: 6px 0; border-bottom: 1px solid #334155; }}
  code {{ background: #0f172a; padding: 2px 6px; border-radius: 4px; }}
</style>
</head>
<body>
<header>
  <div>
    <h1>P3.4 Human Review Console <span class="badge">PRIVATE &bull; NOT FROZEN</span></h1>
    <div class="status-line" id="progress">Loading...</div>
  </div>
  <div style="display:flex; gap:8px;">
    <button class="btn-export" onclick="exportDecisions()">Export Decisions JSON</button>
    <button onclick="clearDecisions()">Reset Local</button>
  </div>
</header>

<div class="container">
  <div class="card protocol">
    <h2 style="margin-top:0;">Review Protocol (Read First)</h2>
    <ol>
      <li><strong>L2 Overlap Queue (71 cases):</strong> Open <code>private/p3/review/packets/p3-b8b76404f1/</code> first. Prioritize the <strong>1 proposed overlap</strong>. Mark true duplicates as <em>overlap</em> (exclude) and template-only matches as <em>distinct</em>.</li>
      <li><strong>Vietnamese Annotation Candidates (750 items):</strong> Switch tabs below. Review each item against the source image:
        <ul>
          <li><strong>Accept:</strong> Question/fields/answer are unambiguously correct, readable, and supported by the image (for Grounded VQA, the red box covers the target value).</li>
          <li><strong>Edit:</strong> Minor typo/value/bbox fix needed — record the correction in the note box.</li>
          <li><strong>Reject:</strong> Unreadable image, wrong pairing, non-existent field, or unanswerable question.</li>
          <li><strong>Ambiguous:</strong> Multiple valid interpretations or missing context (flagged for second review).</li>
        </ul>
      </li>
      <li><strong>External Sign-Offs:</strong> Track the 6 cross-project exclusion inventories and 2 license decisions below.</li>
      <li><strong>Autosave & Handoff:</strong> Decisions autosave in your browser's <code>localStorage</code>. Click <strong>Export Decisions JSON</strong> when done and give me the downloaded file path so I can apply your verdicts cleanly (never modifying raw sources).</li>
    </ol>
  </div>

  <div class="tabs">
    <button id="tab-vi_vqa_grounded" class="active" onclick="selectTab('vi_vqa_grounded')">VI Grounded VQA (150)</button>
    <button id="tab-vi_vqa_answer_only" onclick="selectTab('vi_vqa_answer_only')">VI Answer-only VQA (300)</button>
    <button id="tab-vi_kie" onclick="selectTab('vi_kie')">VI KIE (150)</button>
    <button id="tab-vi_ocr" onclick="selectTab('vi_ocr')">VI OCR (150)</button>
    <button id="tab-signoffs" onclick="selectTab('signoffs')">L2 / Licenses / Owners</button>
  </div>

  <div id="content"></div>
</div>

<script>
const DATA = {payload_json};
const STORE_KEY = "{BATCH}_review_decisions_v1";
let decisions = JSON.parse(localStorage.getItem(STORE_KEY) || "{{}}");
let currentTab = "vi_vqa_grounded";
let currentIdx = 0;

function save() {{
  localStorage.setItem(STORE_KEY, JSON.stringify(decisions));
  updateProgress();
}}

function updateProgress() {{
  const total = DATA.candidates.vi_ocr.length + DATA.candidates.vi_kie.length +
                DATA.candidates.vi_vqa_answer_only.length + DATA.candidates.vi_vqa_grounded.length;
  const done = Object.keys(decisions).filter(k => k.startsWith("p34-")).length;
  document.getElementById("progress").textContent =
    `Reviewed: ${{done}} / ${{total}} VI candidates | L2 queue: ${{DATA.l2_count}} cases pending human review`;
}}

function selectTab(tab) {{
  currentTab = tab;
  currentIdx = 0;
  document.querySelectorAll(".tabs button").forEach(b => b.classList.remove("active"));
  document.getElementById("tab-" + tab).classList.add("active");
  render();
}}

function setDecision(id, verdict) {{
  const note = (document.getElementById("note-" + id) || {{}}).value || "";
  decisions[id] = {{ verdict, note, ts: new Date().toISOString() }};
  save();
  if (currentTab !== "signoffs") {{
    const list = DATA.candidates[currentTab];
    if (currentIdx < list.length - 1) currentIdx++;
  }}
  render();
}}

function render() {{
  updateProgress();
  const el = document.getElementById("content");
  if (currentTab === "signoffs") {{
    const owners = ["BIND-Natural", "BIND-v14-eval", "SCOPE", "STARLIGHT-Bench", "STARLIGHT-TEMPO", "STARLIGHT-confirm"];
    const licenses = ["VietFinTab (non_commercial_research)", "VietnameseTableVQA (needs_review)"];
    el.innerHTML = `
      <div class="card">
        <h3>1. L2 Overlap Review Packets (${{DATA.l2_count}} cases)</h3>
        <p>Packet directory: <code>private/p3/review/packets/p3-b8b76404f1/</code> (70 probably distinct, <strong>1 proposed overlap — review first</strong>).</p>
      </div>
      <div class="card">
        <h3>2. Cross-Project Exclusion Inventories</h3>
        ${{owners.map(o => `<div class="check-row"><input type="checkbox" style="width:auto" id="own-${{o}}" ${{decisions["owner:"+o]?.verdict==="received"?"checked":""}} onchange="decisions['owner:${{o}}']={{verdict:this.checked?'received':'pending',ts:new Date().toISOString()}};save();" /> <span>${{o}} — signed inventory received (<code>docs/p3/handoffs/${{o}}.md</code>)</span></div>`).join("")}}
      </div>
      <div class="card">
        <h3>3. License Decisions</h3>
        ${{licenses.map(l => `<div class="check-row"><input type="checkbox" style="width:auto" id="lic-${{l}}" ${{decisions["lic:"+l]?.verdict==="approved"?"checked":""}} onchange="decisions['lic:${{l}}']={{verdict:this.checked?'approved':'pending',ts:new Date().toISOString()}};save();" /> <span>${{l}}</span></div>`).join("")}}
      </div>`;
    return;
  }}

  const list = DATA.candidates[currentTab];
  if (!list || !list.length) {{
    el.innerHTML = `<div class="card">No items in this tab.</div>`;
    return;
  }}
  const item = list[currentIdx];
  const prev = decisions[item.candidate_id] || {{}};
  const imgSrc = "/canonical/p3-b8b76404f1/" + item.image_path;
  let overlay = "";
  if (item.proposed_bbox_px && item.image_width && item.image_height) {{
    const [x1, y1, x2, y2] = item.proposed_bbox_px;
    overlay = `<svg viewBox="0 0 ${{item.image_width}} ${{item.image_height}}"><rect x="${{x1}}" y="${{y1}}" width="${{x2-x1}}" height="${{y2-y1}}" fill="rgba(239,68,68,0.18)" stroke="#ef4444" stroke-width="3"/></svg>`;
  }} else if (item.fields && item.image_width && item.image_height) {{
    const rects = item.fields.map(f => {{
      const [kx1,ky1,kx2,ky2] = f.key_bbox;
      const [vx1,vy1,vx2,vy2] = f.value_bbox;
      return `<rect x="${{kx1}}" y="${{ky1}}" width="${{kx2-kx1}}" height="${{ky2-ky1}}" fill="none" stroke="#38bdf8" stroke-width="2"/>` +
             `<rect x="${{vx1}}" y="${{vy1}}" width="${{vx2-vx1}}" height="${{vy2-vy1}}" fill="rgba(34,197,94,0.18)" stroke="#22c55e" stroke-width="2"/>`;
    }}).join("");
    overlay = `<svg viewBox="0 0 ${{item.image_width}} ${{item.image_height}}">${{rects}}</svg>`;
  }}

  el.innerHTML = `
    <div class="card">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
        <div><strong>${{item.candidate_id}}</strong> &bull; Family: <code>${{item.document_family_id}}</code> &bull; License: <code>${{item.license_status}}</code> ${{prev.verdict ? `&bull; <span class="badge">${{prev.verdict}}</span>` : ""}}</div>
        <div>
          <button onclick="if(currentIdx>0){{currentIdx--;render();}}">◀ Prev</button>
          <span style="margin:0 8px;">${{currentIdx+1}} / ${{list.length}}</span>
          <button onclick="if(currentIdx<${{list.length-1}}){{currentIdx++;render();}}">Next ▶</button>
        </div>
      </div>
      <div class="grid">
        <div class="img-wrap">
          <img src="${{imgSrc}}" alt="candidate image" />
          ${{overlay}}
        </div>
        <div>
          ${{item.question ? `<p><strong>Question:</strong><br/>${{item.question}}</p>` : ""}}
          ${{item.proposed_answer !== undefined ? `<p><strong>Proposed Answer:</strong> <code>${{item.proposed_answer}}</code></p>` : ""}}
          ${{item.proposed_bbox_px ? `<p><strong>Proposed BBox (px):</strong> <code>${{JSON.stringify(item.proposed_bbox_px)}}</code></p>` : ""}}
          ${{item.fields ? `<p><strong>Proposed Fields:</strong><br/>${{item.fields.map(f => `<div>• <code>${{f.key}}</code> → <code>${{f.value}}</code></div>`).join("")}}</p>` : ""}}
          ${{item.n_regions ? `<p><strong>OCR Regions:</strong> <code>${{item.n_regions}}</code> (${{item.image_width}}×${{item.image_height}})</p>` : ""}}
          <label><strong>Correction / Note (optional):</strong></label>
          <textarea id="note-${{item.candidate_id}}" rows="3" placeholder="If Edit/Reject/Ambiguous, note the fix or reason...">${{prev.note || ""}}</textarea>
          <div style="display:flex; gap:8px; margin-top:12px; flex-wrap:wrap;">
            <button class="accept" onclick="setDecision('${{item.candidate_id}}','accept')">✓ Accept</button>
            <button class="edit" onclick="setDecision('${{item.candidate_id}}','edit')">✎ Edit</button>
            <button class="reject" onclick="setDecision('${{item.candidate_id}}','reject')">✗ Reject</button>
            <button class="ambig" onclick="setDecision('${{item.candidate_id}}','ambiguous')">? Ambiguous</button>
          </div>
        </div>
      </div>
    </div>`;
}}

function exportDecisions() {{
  const blob = new Blob([JSON.stringify({{exported_at: new Date().toISOString(), decisions}}, null, 2)], {{type: "application/json"}});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "{BATCH}_review_decisions.json";
  a.click();
}}

function clearDecisions() {{
  if (confirm("Clear all local review decisions?")) {{
    decisions = {{}};
    save();
    render();
  }}
}}

render();
</script>
</body>
</html>
"""
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"Wrote {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")

if __name__ == "__main__":
    main()
