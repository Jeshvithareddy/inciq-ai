
const form = document.getElementById("analyzeForm");
const fileInput = document.getElementById("product_image");
const dropZone = document.getElementById("dropZone");
document.getElementById("browseBtn").addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", () => {
  document.getElementById("fileName").textContent = fileInput.files[0]?.name || "";
});
["dragenter","dragover"].forEach(evt => dropZone.addEventListener(evt, e => {e.preventDefault();dropZone.classList.add("drag")}));
["dragleave","drop"].forEach(evt => dropZone.addEventListener(evt, e => {e.preventDefault();dropZone.classList.remove("drag")}));
dropZone.addEventListener("drop", e => {
  if (e.dataTransfer.files.length) {
    fileInput.files = e.dataTransfer.files;
    document.getElementById("fileName").textContent = fileInput.files[0].name;
  }
});

function esc(value="") {
  return String(value).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}
function badge(level) {
  const cls = level === "Low concern" ? "low" : (level === "Caution" ? "caution" : (level === "Context dependent" ? "context" : "potential"));
  return `<span class="badge ${cls}">${esc(level)}</span>`;
}
form.addEventListener("submit", async e => {
  e.preventDefault();
  const btn = document.getElementById("analyzeBtn");
  btn.disabled = true; btn.textContent = "Analyzing label...";
  try {
    const response = await fetch("/analyze", {method:"POST", body:new FormData(form)});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Analysis failed");
    document.getElementById("results").classList.remove("hidden");
    document.getElementById("summary").textContent = data.summary;
    document.getElementById("recognitionNote").textContent = data.recognition_note || "";
    document.getElementById("ingredientRows").innerHTML = data.recognized.map(x =>
      `<tr><td>${esc(x.ingredient)}</td><td>${esc(x.function)}</td><td>${badge(x.level)}</td><td>${esc(x.explanation)}${x.references?.length ? `<br><small>Sources: ${x.references.map(ref => `<a href="${esc(ref.url)}" target="_blank" rel="noopener noreferrer">${esc(ref.name)}</a>`).join(" · ")}</small>` : ""}</td></tr>`
    ).join("") || `<tr><td colspan="4">No ingredients matched the local reference database.</td></tr>`;
    const notes = data.personalized_notes || [];
    document.getElementById("personalNotes").innerHTML = notes.length
      ? `<div class="notes"><strong>Personalized notes</strong>${notes.map(esc).join("<br>")}</div>` : "";
    document.getElementById("unknownBox").innerHTML = data.unknown.length
      ? `<div class="notes"><strong>Not recognized yet (${data.unknown.length})</strong>${data.unknown.map(esc).join(", ")}<br><small>These may be valid ingredients missing from the starter database. They are not automatically harmful.</small></div>` : "";
    document.getElementById("disclaimer").textContent = data.disclaimer;
    document.getElementById("results").scrollIntoView({behavior:"smooth"});
  } catch(err) { alert(err.message); }
  finally { btn.disabled = false; btn.innerHTML = 'Analyze ingredients <span>↗</span>'; }
});

document.getElementById("compareBtn").addEventListener("click", async () => {
  const first = document.getElementById("compareA").value;
  const second = document.getElementById("compareB").value;
  if (!first.trim() || !second.trim()) return alert("Paste both ingredient lists first.");
  const btn = document.getElementById("compareBtn"); btn.disabled = true; btn.textContent = "Comparing...";
  try {
    const r = await fetch("/compare", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({first,second})});
    const d = await r.json();
    const section = document.getElementById("compareResults");
    const col = (title, arr) => `<div class="compare-col"><h4>${title} (${arr.length})</h4>${arr.map(x=>`<p>${esc(x.ingredient)}</p>`).join("") || "<p>None recognized</p>"}</div>`;
    section.innerHTML = col("Only in A",d.only_first)+col("Only in B",d.only_second)+col("Shared",d.shared)+`<div class="compare-note">${esc(d.note)}</div>`;
    section.classList.remove("hidden");
  } catch(e) { alert("Comparison failed. Please try again."); }
  finally { btn.disabled = false; btn.textContent = "Compare ingredients ↗"; }
});
