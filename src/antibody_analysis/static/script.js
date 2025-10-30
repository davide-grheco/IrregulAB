const antigens = window.ANTIGENS;
const symbols = ["+", "0", "nt"];
// Mapping between UI symbols and backend values
const symbolValueMap = { "+": 1, "0": 0, "nt": -1 };
const valueSymbolMap = { 1: "+", 0: "0", "-1": "nt" };
function symbolToValue(symbol) {
  return symbolValueMap[symbol];
}
function valueToSymbol(value) {
  // value may be a string or number
  return valueSymbolMap[String(value)];
}
/**
 * antigenTable: Array of row objects, each with:
 *   - row: row number (1-based)
 *   - antigens: { D: '+', C: '0', ... }
 *   - reactions: { liss: 2, enzyme: 0, cold: 1 }
 *
 * Use getAntigenTable() and setAntigenTable() for safe access and updates.
 */
let antigenTable = [];
let resultsBackup = {};

document.addEventListener("DOMContentLoaded", () => {
  generateEditableTable();

  document
    .getElementById("run-liss")
    .addEventListener("change", toggleReactionColumns);
  document
    .getElementById("run-enzyme")
    .addEventListener("change", toggleReactionColumns);
  document
    .getElementById("run-cold")
    .addEventListener("change", toggleReactionColumns);

  fetchPanelLots();

  setupPDFUpload();
});

function generateEditableTable() {
  const tbody = document.querySelector("#antigen-table tbody");
  tbody.innerHTML = "";
  antigenTable = [];

  const doLiss = document.getElementById("run-liss").checked;
  const doEnzyme = document.getElementById("run-enzyme").checked;
  const doCold = document.getElementById("run-cold").checked;

  const nRows = 11;
  for (let i = 0; i < nRows; i++) {
    const row = document.createElement("tr");

    const codeCell = document.createElement("td");
    codeCell.innerText = i + 1;
    row.appendChild(codeCell);

    // Build antigen object for this row
    let antigenObj = {};
    for (let j = 0; j < antigens.length; j++) {
      antigenObj[antigens[j]] = "+";
    }
    // Build reactions object for this row
    let reactionsObj = {
      liss: doLiss ? 0 : null,
      enzyme: doEnzyme ? 0 : null,
      cold: doCold ? 0 : null,
    };
    antigenTable[i] = {
      row: i + 1,
      antigens: antigenObj,
      reactions: reactionsObj,
    };

    // Render antigen cells
    for (let j = 0; j < antigens.length; j++) {
      const antigen = antigens[j];
      const cell = document.createElement("td");
      cell.classList.add("editable");
      cell.innerText = antigenTable[i].antigens[antigen];
      cell.addEventListener("click", () => {
        const current = cell.innerText;
        const idx = symbols.indexOf(current);
        const next = symbols[(idx + 1) % symbols.length];
        cell.innerText = next;
        antigenTable[i].antigens[antigen] = next;
      });
      row.appendChild(cell);
    }

    // Render reaction columns
    [
      { prefix: "liss", enabled: doLiss },
      { prefix: "enzyme", enabled: doEnzyme },
      { prefix: "cold", enabled: doCold },
    ].forEach(({ prefix, enabled }) => {
      const input = document.createElement("input");
      input.type = "number";
      input.min = 0;
      input.max = 4;
      input.name = `${prefix}-${i}`;
      input.classList.add("reaction-input");
      if (!enabled) {
        input.value = "";
        input.disabled = true;
      } else {
        input.value = 0;
        input.disabled = false;
      }
      input.addEventListener("input", function () {
        resultsBackup[`${prefix}-${i}`] = input.value;
        antigenTable[i].reactions[prefix] =
          input.value === "" ? null : parseInt(input.value, 10);
      });
      input.addEventListener("input", function (event) {
        let value = parseInt(event.target.value, 10);
        if (isNaN(value)) {
          event.target.value = resultsBackup[`${prefix}-${i}`] || 0;
          return;
        }
        if (value < 0) {
          event.target.value = 0;
        } else if (value > 4) {
          event.target.value = 4;
        }
        antigenTable[i].reactions[prefix] = parseInt(event.target.value, 10);
      });
      const td = document.createElement("td");
      td.appendChild(input);
      row.appendChild(td);
    });
    tbody.appendChild(row);
  }
}

function populateTableFromPanel(panelData) {
  const columns = panelData.columns;
  const rows = panelData.rows;

  const tbody = document.querySelector("#antigen-table tbody");
  tbody.innerHTML = "";
  antigenTable = [];

  const doLiss = document.getElementById("run-liss").checked;
  const doEnzyme = document.getElementById("run-enzyme").checked;
  const doCold = document.getElementById("run-cold").checked;

  resultsBackup = {};
  const resultColumns = ["liss", "enzyme", "cold"];

  for (let i = 0; i < rows.length; i++) {
    const row = document.createElement("tr");
    const codeCell = document.createElement("td");
    codeCell.innerText = i + 1;
    row.appendChild(codeCell);

    // Build antigen object for this row
    let antigenObj = {};
    for (let j = 0; j < columns.length; j++) {
      const value = rows[i][j];
      let symbol = valueToSymbol(value);
      antigenObj[columns[j]] = symbol;
    }
    // Build reactions object for this row
    let reactionsObj = {
      liss: doLiss ? 0 : null,
      enzyme: doEnzyme ? 0 : null,
      cold: doCold ? 0 : null,
    };
    antigenTable[i] = {
      row: i + 1,
      antigens: antigenObj,
      reactions: reactionsObj,
    };

    // Render antigen cells
    for (let j = 0; j < columns.length; j++) {
      const antigen = columns[j];
      const cell = document.createElement("td");
      cell.classList.add("editable");
      cell.innerText = antigenTable[i].antigens[antigen];
      cell.addEventListener("click", () => {
        const current = cell.innerText;
        const idx = symbols.indexOf(current);
        const next = symbols[(idx + 1) % symbols.length];
        cell.innerText = next;
        antigenTable[i].antigens[antigen] = next;
      });
      row.appendChild(cell);
    }

    // Render reaction columns
    [
      { prefix: "liss", enabled: doLiss },
      { prefix: "enzyme", enabled: doEnzyme },
      { prefix: "cold", enabled: doCold },
    ].forEach(({ prefix, enabled }) => {
      const input = document.createElement("input");
      input.type = "number";
      input.min = 0;
      input.max = 4;
      input.name = `${prefix}-${i}`;
      input.classList.add("reaction-input");
      if (!enabled) {
        input.value = "";
        input.disabled = true;
      } else {
        input.value = 0;
        input.disabled = false;
      }
      input.addEventListener("input", function () {
        resultsBackup[`${prefix}-${i}`] = input.value;
        antigenTable[i].reactions[prefix] =
          input.value === "" ? null : parseInt(input.value, 10);
      });
      input.addEventListener("input", function (event) {
        let value = parseInt(event.target.value, 10);
        if (isNaN(value)) {
          event.target.value = resultsBackup[`${prefix}-${i}`] || 0;
          return;
        }
        if (value < 0) {
          event.target.value = 0;
        } else if (value > 4) {
          event.target.value = 4;
        }
        antigenTable[i].reactions[prefix] = parseInt(event.target.value, 10);
      });
      const td = document.createElement("td");
      td.appendChild(input);
      row.appendChild(td);
    });
    tbody.appendChild(row);
  }
  initializeSelect2();
}

function toggleReactionColumns() {
  const columns = [
    { id: "liss", enabled: document.getElementById("run-liss").checked },
    { id: "enzyme", enabled: document.getElementById("run-enzyme").checked },
    { id: "cold", enabled: document.getElementById("run-cold").checked },
  ];

  columns.forEach(({ id, enabled }) => {
    for (let i = 0; i < antigenTable.length; i++) {
      const input = document.querySelector(`input[name="${id}-${i}"]`);
      if (input) {
        if (enabled) {
          input.disabled = false;
          if (input.value === "") {
            input.value = 0;
          }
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

function getColumnInputValues(prefix) {
  const values = [];
  for (let i = 0; i < antigenTable.length; i++) {
    const input = document.querySelector(`input[name="${prefix}-${i}"]`);
    if (!input || input.disabled || input.value === "") {
      values.push(null);
    } else {
      values.push(parseInt(input.value, 10));
    }
  }
  return values;
}

// Utility: Get and set the antigen table for modularity
function getAntigenTable() {
  return JSON.parse(JSON.stringify(antigenTable)); // deep copy for safety
}

function setAntigenTable(newTable) {
  antigenTable = JSON.parse(JSON.stringify(newTable));
  generateEditableTable(); // re-render table
}

// Utility: Save and restore reactivities for modularity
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
        let input = $(this).find(`input[name="${key}-${rowIdx}"]`);
        if (input.length) input.val(reactivities[rowIdx][key]);
      });
    }
  });
}

async function runAnalysis() {
  // Convert antigenTable to legacy backend format
  const table = antigenTable.map((rowObj) =>
    antigens.map((ag) => symbolToValue(rowObj.antigens[ag]))
  );
  const reactions = antigenTable.map((rowObj) => rowObj.reactions.liss);
  const enzyme = antigenTable.map((rowObj) => rowObj.reactions.enzyme);
  const cold = antigenTable.map((rowObj) => rowObj.reactions.cold);
  try {
    const data = await apiFetch("/api/v1/analyze/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        table: table,
        reactions: reactions,
        enzyme: enzyme,
        cold: cold,
        antigens: antigens,
      }),
    });
    const div = document.getElementById("result");
    const toAssess = data.to_assess.length ? data.to_assess.join(", ") : "None";
    const suspects = data.suspects.length ? data.suspects.join(", ") : "None";
    const unassessable = data.unassessable_antigens.length
      ? data.unassessable_antigens.join(", ")
      : "None";
    const discarded = data.discarded.length
      ? data.discarded.join(", ")
      : "None";
    const combos = data.minimum_valid_combinations;
    const bestCombinations =
      combos && combos.length
        ? `<ul>${combos.map((c) => `<li>(${c.join(", ")})</li>`).join("")}</ul>`
        : "None";
    div.innerHTML = `
      <p><strong>Antigens to Assess:</strong> ${toAssess}</p>
      <p><strong>Suspect Antigens:</strong> ${suspects}</p>
      <p><strong>Unassessable Antigens:</strong> ${unassessable}</p>
      <p><strong>Discarded Antigens:</strong> ${discarded}</p>
      <p><strong>Minimum Antigens Combinations who reproduce the results:</strong> ${bestCombinations}</p>
    `;
  } catch (err) {
    document.getElementById(
      "result"
    ).innerHTML = `<span style='color:red;'>Fetch error: ${err.message}</span>`;
  }
}

async function apiFetch(url, options = {}) {
  const res = await fetch(url, options);
  let result;
  try {
    result = await res.json();
  } catch (e) {
    throw new Error("Invalid JSON response");
  }
  if (!result.success) {
    throw new Error(result.error || "Unknown error");
  }
  return result.data;
}

function setupPDFUpload() {
  const form = document.getElementById("pdf-form");
  if (!form) return;
  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    const savedReactivities = saveReactivities();
    const formData = new FormData(this);
    try {
      const data = await apiFetch("/upload-pdf/", {
        method: "POST",
        body: formData,
      });
      populateTableFromPDF(data.table);
      restoreReactivities(savedReactivities);
    } catch (err) {
      alert("Upload failed: " + err.message);
    }
  });
}

function populateTableFromPDF(tableData) {
  const tbody = document.querySelector("#antigen-table tbody");
  tbody.innerHTML = "";
  antigenTable = [];

  const doLiss = document.getElementById("run-liss").checked;
  const doEnzyme = document.getElementById("run-enzyme").checked;
  const doCold = document.getElementById("run-cold").checked;

  for (let i = 0; i < tableData.length; i++) {
    const row = document.createElement("tr");
    const codeCell = document.createElement("td");
    codeCell.innerText = i + 1;
    row.appendChild(codeCell);

    // Build antigen object for this row
    let antigenObj = {};
    for (let j = 0; j < antigens.length; j++) {
      const raw = tableData[i][j];
      let val = valueToSymbol(raw);
      antigenObj[antigens[j]] = val;
    }
    // Build reactions object for this row
    let reactionsObj = {
      liss: doLiss ? 0 : null,
      enzyme: doEnzyme ? 0 : null,
      cold: doCold ? 0 : null,
    };
    antigenTable[i] = {
      row: i + 1,
      antigens: antigenObj,
      reactions: reactionsObj,
    };

    // Render antigen cells
    for (let j = 0; j < antigens.length; j++) {
      const antigen = antigens[j];
      const cell = document.createElement("td");
      cell.classList.add("editable");
      cell.innerText = antigenTable[i].antigens[antigen];
      cell.addEventListener("click", () => {
        const current = cell.innerText;
        const idx = symbols.indexOf(current);
        const next = symbols[(idx + 1) % symbols.length];
        cell.innerText = next;
        antigenTable[i].antigens[antigen] = next;
      });
      row.appendChild(cell);
    }

    // Render reaction columns
    [
      { prefix: "liss", enabled: doLiss },
      { prefix: "enzyme", enabled: doEnzyme },
      { prefix: "cold", enabled: doCold },
    ].forEach(({ prefix, enabled }) => {
      const input = document.createElement("input");
      input.type = "number";
      input.min = 0;
      input.max = 4;
      input.name = `${prefix}-${i}`;
      input.classList.add("reaction-input");
      if (!enabled) {
        input.value = "";
        input.disabled = true;
      } else {
        input.value = 0;
        input.disabled = false;
      }
      input.addEventListener("input", function () {
        antigenTable[i].reactions[prefix] =
          input.value === "" ? null : parseInt(input.value, 10);
      });
      input.addEventListener("input", function (event) {
        let value = parseInt(event.target.value, 10);
        if (isNaN(value)) {
          event.target.value = 0;
          return;
        }
        if (value < 0) {
          event.target.value = 0;
        } else if (value > 4) {
          event.target.value = 4;
        }
        antigenTable[i].reactions[prefix] = parseInt(event.target.value, 10);
      });
      const td = document.createElement("td");
      td.appendChild(input);
      row.appendChild(td);
    });
    tbody.appendChild(row);
  }
}

function matchStart(params, data) {
  if ($.trim(params.term) === "") {
    return data;
  }

  if (typeof data.children === "undefined") {
    if (data.text.toUpperCase().indexOf(params.term.toUpperCase()) === 0) {
      return data;
    }
    return null;
  }

  var filteredChildren = [];
  $.each(data.children, function (idx, child) {
    if (child.text.toUpperCase().indexOf(params.term.toUpperCase()) === 0) {
      filteredChildren.push(child);
    }
  });

  if (filteredChildren.length) {
    var modifiedData = $.extend({}, data, true);
    modifiedData.children = filteredChildren;
    return modifiedData;
  }

  return null;
}

function initializeSelect2() {
  $("#panel-select").select2({
    matcher: matchStart,
    placeholder: "-- Select a panel --",
    allowClear: true,
    dropdownParent: $("#select-container"),
  });

  $("#panel-select").on("change", function () {
    loadSelectedPanel();
  });
}

async function loadSelectedPanel() {
  const select = document.getElementById("panel-select");
  const selectedLot = select.value;
  if (!selectedLot) {
    alert("Please select a panel.");
    return;
  }
  const savedReactivities = saveReactivities();
  try {
    const res = await fetch(
      `/api/v1/panels/${encodeURIComponent(selectedLot)}/`
    );
    const result = await res.json();
    if (!result.success) throw new Error(result.error || "Unknown error");
    populateTableFromPanel(result.data.panel);
    restoreReactivities(savedReactivities);
  } catch (err) {
    alert("Error loading panel: " + err.message);
  }
}

async function fetchPanelLots() {
  try {
    const res = await fetch("/api/v1/panels/");
    const result = await res.json();
    if (!result.success) throw new Error(result.error || "Unknown error");
    const select = document.getElementById("panel-select");
    select.innerHTML = "";
    result.data.lots.forEach((lot) => {
      const option = document.createElement("option");
      option.value = lot;
      option.textContent = lot;
      select.appendChild(option);
    });
    initializeSelect2();
  } catch (err) {
    alert("Error fetching panel lots: " + err.message);
  }
}
