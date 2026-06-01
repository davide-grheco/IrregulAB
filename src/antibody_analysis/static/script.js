const antigens = window.ANTIGENS;
const symbols = ["+", "0", "nt"];
const symbolValueMap = { "+": 1, "0": 0, "nt": -1 };
const valueSymbolMap = { 1: "+", 0: "0", "-1": "nt" };

function getCsrfToken() {
  const match = document.cookie.match(/csrftoken=([^;]+)/);
  return match ? match[1] : "";
}

function showNotification(message, type = "danger") {
  const area = document.getElementById("notification-area");
  area.innerHTML = `
    <div class="notification is-${type} is-light mb-4" style="padding: 0.75rem 1rem; font-size: 0.875rem;">
      <button class="delete is-small" onclick="this.parentElement.remove()"></button>
      ${message}
    </div>`;
}

function clearNotification() {
  document.getElementById("notification-area").innerHTML = "";
}

function setSymbol(cell, symbol) {
  cell.innerText = symbol;
  cell.setAttribute("data-symbol", symbol);
}

function symbolToValue(symbol) { return symbolValueMap[symbol]; }
function valueToSymbol(value)  { return valueSymbolMap[String(value)]; }

let antigenTable = [];
let resultsBackup = {};
let lastAnalysisResult = null;

document.addEventListener("DOMContentLoaded", () => {
  generateEditableTable();

  document.getElementById("run-liss").addEventListener("change", toggleReactionColumns);
  document.getElementById("run-enzyme").addEventListener("change", toggleReactionColumns);
  document.getElementById("run-cold").addEventListener("change", toggleReactionColumns);

  fetchPanelLots();
  setupPDFUpload();
});

// ── Table generation ──────────────────────────────────────────────────────────

function generateEditableTable() {
  const defaultRow = Object.fromEntries(antigens.map((a) => [a, "+"]));
  renderTable(Array.from({ length: 11 }, () => ({ ...defaultRow })));
}

function populateTableFromPanel(panelData) {
  const antigenRows = panelData.rows.map((row) =>
    Object.fromEntries(
      panelData.columns.map((col, j) => [col, valueToSymbol(row[j]) ?? "+"])
    )
  );
  renderTable(antigenRows);
  initializeSelect2();
}

function renderTable(antigenRows) {
  const tbody = document.querySelector("#antigen-table tbody");
  tbody.innerHTML = "";
  antigenTable = [];
  resultsBackup = {};

  const doLiss   = document.getElementById("run-liss").checked;
  const doEnzyme = document.getElementById("run-enzyme").checked;
  const doCold   = document.getElementById("run-cold").checked;

  antigenRows.forEach((antigenMap, i) => {
    antigenTable[i] = {
      row: i + 1,
      antigens: { ...antigenMap },
      reactions: {
        liss:   doLiss   ? 0 : null,
        enzyme: doEnzyme ? 0 : null,
        cold:   doCold   ? 0 : null,
      },
    };

    const tr = document.createElement("tr");

    const codeCell = document.createElement("td");
    codeCell.innerText = i + 1;
    tr.appendChild(codeCell);

    for (const antigen of antigens) {
      const cell = document.createElement("td");
      cell.classList.add("editable");
      setSymbol(cell, antigenTable[i].antigens[antigen] ?? "+");
      cell.addEventListener("click", () => {
        const next = symbols[(symbols.indexOf(cell.innerText) + 1) % symbols.length];
        setSymbol(cell, next);
        antigenTable[i].antigens[antigen] = next;
      });
      tr.appendChild(cell);
    }

    for (const { prefix, enabled } of [
      { prefix: "liss",   enabled: doLiss },
      { prefix: "enzyme", enabled: doEnzyme },
      { prefix: "cold",   enabled: doCold },
    ]) {
      const input = document.createElement("input");
      input.type = "number";
      input.min = 0;
      input.max = 4;
      input.name = `${prefix}-${i}`;
      input.classList.add("reaction-input");
      input.disabled = !enabled;
      input.value = enabled ? 0 : "";

      input.addEventListener("input", function (event) {
        let value = parseInt(event.target.value, 10);
        if (isNaN(value)) {
          event.target.value = resultsBackup[`${prefix}-${i}`] ?? 0;
          return;
        }
        value = Math.max(0, Math.min(4, value));
        event.target.value = value;
        resultsBackup[`${prefix}-${i}`] = value;
        antigenTable[i].reactions[prefix] = value;
      });

      const td = document.createElement("td");
      td.appendChild(input);
      tr.appendChild(td);
    }

    tbody.appendChild(tr);
  });
}

function openHelp() { document.getElementById("help-modal").classList.add("is-active"); }
function closeHelp() { document.getElementById("help-modal").classList.remove("is-active"); }

function resetTable() {
  generateEditableTable();
  clearNotification();
  lastAnalysisResult = null;
  document.getElementById("result").innerHTML = "";
}

// ── Reaction column toggling ──────────────────────────────────────────────────

function toggleReactionColumns() {
  const columns = [
    { id: "liss",   enabled: document.getElementById("run-liss").checked },
    { id: "enzyme", enabled: document.getElementById("run-enzyme").checked },
    { id: "cold",   enabled: document.getElementById("run-cold").checked },
  ];

  columns.forEach(({ id, enabled }) => {
    for (let i = 0; i < antigenTable.length; i++) {
      const input = document.querySelector(`input[name="${id}-${i}"]`);
      if (input) {
        if (enabled) {
          input.disabled = false;
          if (input.value === "") input.value = 0;
          antigenTable[i].reactions[id] = parseInt(input.value, 10);
        } else {
          input.disabled = true;
          input.value = "";
          antigenTable[i].reactions[id] = null;
        }
      }
    }
  });
}

// ── Save/restore reactivities across panel loads ──────────────────────────────

function saveReactivities() {
  let reactivities = {};
  $("#antigen-table tbody tr").each(function () {
    let rowIdx = $(this).find("td:first").text().trim() - 1;
    reactivities[rowIdx] = { ...antigenTable[rowIdx].reactions };
  });
  return reactivities;
}

function restoreReactivities(reactivities) {
  $("#antigen-table tbody tr").each(function () {
    let rowIdx = $(this).find("td:first").text().trim() - 1;
    if (reactivities[rowIdx]) {
      Object.keys(reactivities[rowIdx]).forEach((key) => {
        antigenTable[rowIdx].reactions[key] = reactivities[rowIdx][key];
        const input = $(this).find(`input[name="${key}-${rowIdx}"]`);
        if (input.length) input.val(reactivities[rowIdx][key]);
      });
    }
  });
}

// ── Analysis ──────────────────────────────────────────────────────────────────

async function runAnalysis() {
  const btn = document.getElementById("run-analysis");
  btn.classList.add("is-loading");
  btn.disabled = true;
  clearNotification();

  const table     = antigenTable.map((r) => antigens.map((ag) => symbolToValue(r.antigens[ag])));
  const reactions = antigenTable.map((r) => r.reactions.liss);
  const enzyme    = antigenTable.map((r) => r.reactions.enzyme);
  const cold      = antigenTable.map((r) => r.reactions.cold);

  try {
    const data = await apiFetch("/api/v1/analyze/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ table, reactions, enzyme, cold, antigens }),
    });
    lastAnalysisResult = data;
    renderResults(data);
  } catch (err) {
    showNotification("Analysis failed: " + err.message);
  } finally {
    btn.classList.remove("is-loading");
    btn.disabled = false;
  }
}

function renderResults(data) {
  const tagList = (items, cls) =>
    items.length
      ? `<div class="tags">${items.map((a) => `<span class="tag is-medium ${cls}">${a}</span>`).join("")}</div>`
      : `<span class="result-empty">None</span>`;

  const combos = data.minimum_valid_combinations;
  const combosHtml = combos && combos.length
    ? combos.map((c, i) =>
        `<div class="tags mb-1">
           <span class="tag is-medium is-light has-text-grey">${i + 1}.</span>
           ${c.map((a) => `<span class="tag is-medium is-dark">${a}</span>`).join("")}
         </div>`
      ).join("")
    : `<span class="result-empty">None</span>`;

  document.getElementById("result").innerHTML = `
    <div class="result-section">
      <p class="result-label">Antigens to Assess</p>
      ${tagList(data.to_assess, "is-info is-light")}
    </div>
    <div class="result-section">
      <p class="result-label">Suspect Antigens</p>
      ${tagList(data.suspects, "is-danger is-light")}
    </div>
    <div class="result-section">
      <p class="result-label">Unassessable</p>
      ${tagList(data.unassessable_antigens, "is-warning is-light")}
    </div>
    <div class="result-section">
      <p class="result-label">Discarded</p>
      ${tagList(data.discarded, "is-light")}
    </div>
    <div class="result-section">
      <p class="result-label">Minimum Valid Combinations</p>
      ${combosHtml}
    </div>
    <div class="result-actions">
      <button class="button is-small is-light" onclick="copyResults()">
        <span class="icon"><i class="fa-solid fa-copy"></i></span><span>Copy</span>
      </button>
      <button class="button is-small is-light" onclick="downloadResults()">
        <span class="icon"><i class="fa-solid fa-download"></i></span><span>Download</span>
      </button>
    </div>
  `;

  document.getElementById("result").scrollIntoView({ behavior: "smooth", block: "nearest" });
}

// ── Export ────────────────────────────────────────────────────────────────────

function formatResultsAsText() {
  if (!lastAnalysisResult) return "";
  const d = lastAnalysisResult;
  const lines = [
    `Antigens to Assess:   ${d.to_assess.length ? d.to_assess.join(", ") : "None"}`,
    `Suspect Antigens:     ${d.suspects.length ? d.suspects.join(", ") : "None"}`,
    `Unassessable:         ${d.unassessable_antigens.length ? d.unassessable_antigens.join(", ") : "None"}`,
    `Discarded:            ${d.discarded.length ? d.discarded.join(", ") : "None"}`,
    "",
    "Minimum Valid Combinations:",
  ];
  if (d.minimum_valid_combinations && d.minimum_valid_combinations.length) {
    d.minimum_valid_combinations.forEach((c, i) => lines.push(`  ${i + 1}. ${c.join(", ")}`));
  } else {
    lines.push("  None");
  }
  return lines.join("\n");
}

async function copyResults() {
  try {
    await navigator.clipboard.writeText(formatResultsAsText());
    showNotification("Results copied to clipboard.", "success");
  } catch {
    showNotification("Could not copy to clipboard.");
  }
}

function downloadResults() {
  const blob = new Blob([formatResultsAsText()], { type: "text/plain" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "irregulab-analysis.txt";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

// ── API ───────────────────────────────────────────────────────────────────────

async function apiFetch(url, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  if (method !== "GET" && method !== "HEAD") {
    options.headers = options.headers || {};
    options.headers["X-CSRFToken"] = getCsrfToken();
  }
  const res = await fetch(url, options);
  let result;
  try {
    result = await res.json();
  } catch {
    throw new Error("Invalid JSON response");
  }
  if (!result.success) throw new Error(result.error || "Unknown error");
  return result.data;
}

// ── PDF upload ────────────────────────────────────────────────────────────────

let selectedPDFFile = null;

function setupPDFUpload() {
  const dropzone = document.getElementById("pdf-dropzone");
  const fileInput = document.getElementById("pdf-file-input");
  const form = document.getElementById("pdf-form");
  if (!dropzone || !form) return;

  dropzone.addEventListener("click", () => fileInput.click());

  fileInput.addEventListener("change", () => {
    if (fileInput.files[0]) selectFile(fileInput.files[0]);
  });

  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("is-dragover");
  });

  dropzone.addEventListener("dragleave", (e) => {
    if (!dropzone.contains(e.relatedTarget)) dropzone.classList.remove("is-dragover");
  });

  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("is-dragover");
    const file = e.dataTransfer.files[0];
    if (file) selectFile(file);
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!selectedPDFFile) {
      showNotification("Please select a PDF file first.");
      return;
    }
    const btn = document.getElementById("pdf-submit");
    btn.classList.add("is-loading");
    btn.disabled = true;
    clearNotification();

    const formData = new FormData();
    formData.append("file", selectedPDFFile);
    const savedReactivities = saveReactivities();
    try {
      const data = await apiFetch("/api/v1/upload-pdf/", { method: "POST", body: formData });
      populateTableFromPanel(data.panel);
      restoreReactivities(savedReactivities);
      showNotification("PDF loaded successfully.", "success");
    } catch (err) {
      showNotification("Upload failed: " + err.message);
    } finally {
      btn.classList.remove("is-loading");
      btn.disabled = false;
    }
  });
}

function selectFile(file) {
  if (!file.name.toLowerCase().endsWith(".pdf")) {
    showNotification("Please select a PDF file.");
    return;
  }
  selectedPDFFile = file;
  const dropzone = document.getElementById("pdf-dropzone");
  dropzone.classList.add("has-file");
  document.getElementById("pdf-file-name").textContent = file.name;
}

// ── Panel selector ────────────────────────────────────────────────────────────

function matchStart(params, data) {
  if ($.trim(params.term) === "") return data;
  if (typeof data.children === "undefined") {
    return data.text.toUpperCase().indexOf(params.term.toUpperCase()) === 0 ? data : null;
  }
  const filteredChildren = data.children.filter(
    (child) => child.text.toUpperCase().indexOf(params.term.toUpperCase()) === 0
  );
  return filteredChildren.length ? { ...data, children: filteredChildren } : null;
}

function initializeSelect2() {
  $("#panel-select").select2({
    matcher: matchStart,
    placeholder: "-- Select a panel --",
    allowClear: true,
    dropdownParent: $("#select-container"),
  });
  $("#panel-select").on("change", loadSelectedPanel);
}

async function loadSelectedPanel() {
  const selectedLot = document.getElementById("panel-select").value;
  if (!selectedLot) return;
  clearNotification();
  const savedReactivities = saveReactivities();
  try {
    const data = await apiFetch(`/api/v1/panels/${encodeURIComponent(selectedLot)}/`);
    populateTableFromPanel(data.panel);
    restoreReactivities(savedReactivities);
  } catch (err) {
    showNotification("Error loading panel: " + err.message);
  }
}

async function fetchPanelLots() {
  try {
    const res = await fetch("/api/v1/panels/");
    const result = await res.json();
    if (!result.success) throw new Error(result.error || "Unknown error");
    const select = document.getElementById("panel-select");
    select.innerHTML = '<option value=""></option>';
    result.data.lots.forEach((lot) => {
      const option = document.createElement("option");
      option.value = lot;
      option.textContent = lot;
      select.appendChild(option);
    });
    initializeSelect2();
  } catch (err) {
    showNotification("Could not load panel list: " + err.message);
  }
}
