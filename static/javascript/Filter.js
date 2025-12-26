document.addEventListener("DOMContentLoaded", () => {
    // ============================================================
    // 0. Local cache helpers for notes (fallback + sync)
    // ============================================================
    const LOCAL_CACHE_KEY = "case_notes_cache_v1";

    function loadLocalNotes() {
        try {
            const raw = localStorage.getItem(LOCAL_CACHE_KEY);
            return raw ? JSON.parse(raw) : {};
        } catch (e) {
            console.warn("Could not read local notes cache:", e);
            return {};
        }
    }

    function saveLocalNotes(cache) {
        try {
            localStorage.setItem(LOCAL_CACHE_KEY, JSON.stringify(cache));
        } catch (e) {
            console.warn("Could not save local notes cache:", e);
        }
    }

    function setLocalNote(caseNo, note, timestamp, pending = true) {
        const cache = loadLocalNotes();
        cache[caseNo] = { note: note || "", timestamp: timestamp || "", pending: !!pending };
        saveLocalNotes(cache);
    }

    function clearLocalNotePending(caseNo) {
        const cache = loadLocalNotes();
        if (cache[caseNo]) {
            cache[caseNo].pending = false;
            saveLocalNotes(cache);
        }
    }

    // Try to re-send pending notes to server
    async function syncPendingNotes() {
        const cache = loadLocalNotes();
        const pendingEntries = Object.entries(cache).filter(([k, v]) => v && v.pending);
        if (pendingEntries.length === 0) return;

        for (const [caseNo, data] of pendingEntries) {
            try {
                const res = await fetch("/update_case_note", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ case_no: caseNo, note: data.note, timestamp: data.timestamp })
                });
                if (res.ok) {
                    clearLocalNotePending(caseNo);
                } else {
                    console.warn("Sync note failed for", caseNo, "status:", res.status);
                }
            } catch (err) {
                console.warn("Sync note network error for", caseNo, err);
            }
        }
    }

    // Kick off background sync attempts
    syncPendingNotes();
    setInterval(syncPendingNotes, 30000);

    // ============================================================
    // 1. PDF DOWNLOAD LISTENER
    // ============================================================
    const downloadPDFBtn = document.getElementById("downloadPDFBtn");
    if (downloadPDFBtn) {
        downloadPDFBtn.addEventListener("click", function (e) {
            e.preventDefault();
            if (typeof downloadFilteredPDF === "function") {
                downloadFilteredPDF();
            } else {
                alert("PDF Download function not found. Please check index.js");
            }
        });
    }

    // ============================================================
    // 2. FILTER CONFIGURATION & LOGIC
    // ============================================================
    const EXCLUDED_COLUMNS = [
        "sr. no", "sr no", "action",
        "last hearing date", "last_hearing_date",
        "next date of hearing", "next_date_of_hearing",
        "due diligence due dates", "dd_due_dates"
    ];

    const table = document.getElementById("editable-table");
    if (!table) return;

    const headers = table.querySelectorAll("thead th");
    const rows = Array.from(table.querySelectorAll("tbody tr"));
    let activeFilters = {};

    // --- Initialize Multi-Selects ---
    headers.forEach((th, colIndex) => {
        let colName = th.childNodes[0] && th.childNodes[0].nodeType === 3 ? th.childNodes[0].textContent.trim() : th.innerText.trim();
        colName = colName.split("\n")[0].toLowerCase();

        if (EXCLUDED_COLUMNS.some(ex => colName.includes(ex))) return;
        createMultiSelectDropdown(th, colIndex);
    });

    // --- Create UI Function ---
    function createMultiSelectDropdown(th, colIndex) {
        const uniqueValues = new Set();
        rows.forEach(row => {
            const cell = row.cells[colIndex];
            if (!cell) return;
            let val = cell.innerText.trim();
            if (cell.querySelector('select')) val = cell.querySelector('select').value.trim();
            if (val) uniqueValues.add(val);
        });

        if (uniqueValues.size === 0) return;

        const wrapper = document.createElement("div");
        wrapper.className = "filter-wrapper";

        const btn = document.createElement("button");
        btn.className = "filter-icon-btn";
        btn.innerHTML = '<i class="fas fa-filter"></i>';
        btn.title = "Filter";

        const dropdown = document.createElement("div");
        dropdown.className = "custom-filter-dropdown";
        dropdown.id = `custom-dropdown-${colIndex}`;

        // Actions
        const actionsDiv = document.createElement("div");
        actionsDiv.className = "filter-actions";
        actionsDiv.innerHTML = `
            <button class="btn-select-all">Select All</button>
            <button class="btn-clear-all">Deselect All</button>
        `;
        dropdown.appendChild(actionsDiv);

        // List
        const listDiv = document.createElement("div");
        Array.from(uniqueValues).sort().forEach(val => {
            const itemDiv = document.createElement("div");
            itemDiv.className = "filter-item";
            itemDiv.innerHTML = `<label><input type="checkbox" value="${val}"> ${val}</label>`;
            itemDiv.querySelector("input").addEventListener("change", () => {
                updateFilterState(colIndex, dropdown);
                applyAllFilters();
            });
            listDiv.appendChild(itemDiv);
        });
        dropdown.appendChild(listDiv);

        wrapper.appendChild(btn);
        th.appendChild(wrapper);

        // --- Event Handlers ---
        btn.addEventListener("click", (e) => {
            e.stopPropagation();
            const isAlreadyOpen = dropdown.classList.contains('active');
            closeAllDropdowns();

            if (!isAlreadyOpen) {
                document.body.appendChild(dropdown); // Move to body
                const rect = btn.getBoundingClientRect();
                dropdown.style.top = (rect.bottom + 2) + "px";
                dropdown.style.left = rect.left + "px";
                dropdown.classList.add("active");
            }
        });

        dropdown.addEventListener("click", (e) => e.stopPropagation());

        actionsDiv.querySelector(".btn-select-all").addEventListener("click", () => {
            dropdown.querySelectorAll("input[type='checkbox']").forEach(cb => cb.checked = true);
            updateFilterState(colIndex, dropdown);
            applyAllFilters();
        });

        actionsDiv.querySelector(".btn-clear-all").addEventListener("click", () => {
            dropdown.querySelectorAll("input[type='checkbox']").forEach(cb => cb.checked = false);
            updateFilterState(colIndex, dropdown);
            applyAllFilters();
        });
    }

    function closeAllDropdowns() {
        document.querySelectorAll(".custom-filter-dropdown").forEach(d => {
            d.classList.remove("active");
        });
    }

    function updateFilterState(colIndex, dropdown) {
        const checked = Array.from(dropdown.querySelectorAll("input[type='checkbox']:checked")).map(cb => cb.value);
        if (checked.length > 0) activeFilters[colIndex] = new Set(checked);
        else delete activeFilters[colIndex];
    }

    // ============================================================
    // THIS IS THE UPDATED FUNCTION TO FIX THE "0" ISSUE
    // ============================================================
    function applyAllFilters() {
        let visibleCount = 0;
        const df = getDateFilterValues();

        // 1. Check if we actually have any active filters
        const hasCheckboxFilters = Object.keys(activeFilters).length > 0;
        // 2. Check if any date input has a value
        const hasDateFilters = Object.values(df).some(val => val !== "" && val !== null);
        
        // This boolean tells us if the user is currently filtering or not
        const isFiltering = hasCheckboxFilters || hasDateFilters;

        rows.forEach(row => {
            let show = true;
            for (const [idx, set] of Object.entries(activeFilters)) {
                let val = row.cells[idx]?.innerText.trim() || "";
                if (row.cells[idx]?.querySelector('select')) val = row.cells[idx].querySelector('select').value.trim();
                if (!set.has(val)) { show = false; break; }
            }
            if (show && !checkDateMatch(row, df)) show = false;
            
            row.style.display = show ? "" : "none";
            if (show) visibleCount++;
        });

        // FIX: If we are filtering, show the count. If NOT filtering (cleared), show 0.
        if (document.getElementById("openCloseCount")) {
            document.getElementById("openCloseCount").textContent = isFiltering ? visibleCount : 0;
        }

        // Optional: Update Total Records to show how many remain on screen
        if (document.getElementById("totalRecords")) {
            document.getElementById("totalRecords").textContent = `Total Records: ${visibleCount}`;
        }
    }

    function getDateFilterValues() {
        return {
            lhFrom: document.getElementById("lastHearingDateFromFilter")?.value,
            lhTo: document.getElementById("lastHearingDateToFilter")?.value,
            nhFrom: document.getElementById("nextHearingDateFromFilter")?.value,
            nhTo: document.getElementById("nextHearingDateToFilter")?.value,
            ddFrom: document.getElementById("ddDateFromFilter")?.value,
            ddTo: document.getElementById("ddDateToFilter")?.value
        };
    }

    function checkDateMatch(row, f) {
        const getIdx = (txt) => Array.from(headers).findIndex(th => th.innerText.toLowerCase().includes(txt));
        const getVal = (idx) => row.cells[idx]?.querySelector("input[type='date']")?.value || row.cells[idx]?.innerText.trim() || "";

        const lhVal = getVal(getIdx("last hearing date"));
        if (f.lhFrom && lhVal < f.lhFrom) return false;
        if (f.lhTo && lhVal > f.lhTo) return false;

        const nhVal = getVal(getIdx("next date of hearing"));
        if (f.nhFrom && nhVal < f.nhFrom) return false;
        if (f.nhTo && nhVal > f.nhTo) return false;

        const ddVal = getVal(getIdx("due diligence due"));
        if (f.ddFrom && ddVal < f.ddFrom) return false;
        if (f.ddTo && ddVal > f.ddTo) return false;

        return true;
    }

    // --- Global Listeners ---
    document.addEventListener("click", closeAllDropdowns);
    window.addEventListener("scroll", (e) => {
        if (e.target.classList && e.target.classList.contains("custom-filter-dropdown")) return;
        closeAllDropdowns();
    }, true);

    document.querySelectorAll("thead input[type='date']").forEach(i => i.addEventListener("change", applyAllFilters));

    const masterClearBtn = document.getElementById("clear-filters-btn");
    if (masterClearBtn) {
        masterClearBtn.addEventListener("click", () => {
            // Reset dates
            document.querySelectorAll("thead input[type='date']").forEach(i => i.value = "");
            // Uncheck all boxes
            document.querySelectorAll(".custom-filter-dropdown input[type='checkbox']").forEach(cb => cb.checked = false);
            // Reset active filters
            activeFilters = {};
            // Re-run filter logic (which will now see isFiltering = false and set count to 0)
            applyAllFilters();
        });
    }

    if (typeof initializeDateInputs === "function") initializeDateInputs();
    if (typeof initializeOpenCloseDropdowns === "function") initializeOpenCloseDropdowns();

    // ============================================================
    // 3. CASE NO LINK NAVIGATION & NOTES
    // ============================================================
    const caseNoIndex = Array.from(headers).findIndex(th =>
    th.innerText.toLowerCase().includes("case no") ||
    th.innerText.toLowerCase().includes("case_no")
);

// Style Case No. column cells
if (caseNoIndex !== -1) {
    rows.forEach(row => {
        const cell = row.cells[caseNoIndex];
        if (cell) {
            cell.style.color = "#007BFF";
            cell.style.textDecoration = "underline";
            cell.style.cursor = "pointer";
        }
    });
}

// Handle click event
table.addEventListener("click", function (event) {
    const cell = event.target.closest("td");
    if (!cell) return;

    if (cell.cellIndex === caseNoIndex) {
        if (event.target.closest(".cell-note")) return;

        const caseNo = cell.innerText.trim();
        if (caseNo) {
            window.location.href = `/case_history?case_no=${encodeURIComponent(caseNo)}`;
        }
    }
});


    function addOrUpdateNoteIcon(caseNoCell, caseNoText, initialNote = "", initialTimestamp = "") {
        if (!caseNoCell) return;
        let noteIcon = caseNoCell.querySelector(".cell-note");
        if (!noteIcon) {
            noteIcon = document.createElement("span");
            noteIcon.className = "cell-note";
            noteIcon.innerHTML = '<i class="fas fa-comment-dots"></i>';
            noteIcon.style.cursor = "pointer";
            noteIcon.style.marginLeft = "5px";
            noteIcon.title = "Click to add note";
            caseNoCell.appendChild(noteIcon);
        }

        noteIcon.setAttribute("data-note", initialNote || "");
        noteIcon.setAttribute("data-timestamp", initialTimestamp || "");
        noteIcon.style.color = initialNote ? "#007bff" : "#999";
        noteIcon.title = initialNote ? `Note: ${initialNote}\nUpdated on: ${initialTimestamp}` : "Click to add note";

        noteIcon.replaceWith(noteIcon.cloneNode(true));
        noteIcon = caseNoCell.querySelector(".cell-note");

        noteIcon.addEventListener("click", () => {
            const currentNote = noteIcon.getAttribute("data-note") || "";
            const newNote = prompt(`Note for ${caseNoText}`, currentNote);
            if (newNote === null) return;

            const trimmed = newNote.trim();
            const timestamp = new Date().toLocaleString("en-IN", {
                day: "2-digit", month: "2-digit", year: "numeric",
                hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: true
            });

            noteIcon.setAttribute("data-note", trimmed);
            noteIcon.setAttribute("data-timestamp", timestamp);
            noteIcon.title = trimmed ? `Note: ${trimmed}\nUpdated on: ${timestamp}` : "Click to add note";
            noteIcon.style.color = trimmed ? "#007bff" : "#999";

            setLocalNote(caseNoText, trimmed, timestamp, true);

            fetch("/update_case_note", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    case_no: caseNoText,
                    note: trimmed,
                    timestamp: timestamp
                }),
            }).then(res => {
                if (res.ok) {
                    clearLocalNotePending(caseNoText);
                }
            }).catch((err) => {
                console.warn("Network error saving note for", caseNoText, err);
            });
        });
    }

    fetch("/get_case_notes")
        .then((res) => res.json())
        .then((serverData) => {
            if (caseNoIndex === -1) return;
            const localCache = loadLocalNotes();

            rows.forEach((row) => {
                const caseNoCell = row.cells[caseNoIndex];
                if (!caseNoCell) return;
                const caseNoText = caseNoCell.innerText.trim();
                if (!caseNoText) return;

                const serverEntry = serverData && serverData[caseNoText] ? serverData[caseNoText] : {};
                const localEntry = localCache[caseNoText] || {};

                const note = localEntry.note || serverEntry.note || "";
                const ts = localEntry.timestamp || serverEntry.timestamp || "";

                addOrUpdateNoteIcon(caseNoCell, caseNoText, note, ts);
            });
        })
        .catch((err) => {
            const localCache = loadLocalNotes();
            if (caseNoIndex === -1) return;
            rows.forEach((row) => {
                const caseNoCell = row.cells[caseNoIndex];
                if (!caseNoCell) return;
                const caseNoText = caseNoCell.innerText.trim();
                const localEntry = localCache[caseNoText] || {};
                addOrUpdateNoteIcon(caseNoCell, caseNoText, localEntry.note || "", localEntry.timestamp || "");
            });
        });

    console.log("Filters, Navigation & Persistent Notes initialized.");
});

// ==============================================================
// 5. COLUMN SELECTOR & UTILS
// ==============================================================
(function () {
    const COLUMNS_TO_EXCLUDE = [0];
    const colBtn = document.getElementById("columnSelectorBtn");
    const panel = document.getElementById("columnSelectorPanel");
    const checkboxesContainer = document.getElementById("columnCheckboxes");
    const selectAllBtn = document.getElementById("selectAllCols");
    const deselectAllBtn = document.getElementById("deselectAllCols");
    const table = document.getElementById("editable-table");

    if (!colBtn || !panel || !checkboxesContainer || !table) return;

    function buildColumnList() {
        checkboxesContainer.innerHTML = "";
        const headers = Array.from(table.querySelectorAll("thead th"));
        headers.forEach((th, index) => {
            if (COLUMNS_TO_EXCLUDE.includes(index)) return;
            if (th.style.display === 'none' && th.classList.contains('action-col')) return;
            let colName = th.childNodes[0] && th.childNodes[0].nodeType === 3 ? th.childNodes[0].textContent.trim() : th.innerText.trim();
            colName = colName.split("\n")[0];

            const row = document.createElement("div");
            row.className = "column-checkbox-row";
            row.style.padding = "2px 5px";

            const cb = document.createElement("input");
            cb.type = "checkbox";
            cb.id = `col_chk_${index}`;
            cb.className = "col-visibility-checkbox";
            cb.dataset.colIndex = index;
            cb.checked = th.style.display !== "none";
            cb.style.marginRight = "8px";

            const lbl = document.createElement("label");
            lbl.htmlFor = cb.id;
            lbl.innerText = colName || `Column ${index + 1}`;
            lbl.style.cursor = "pointer";

            cb.addEventListener("change", () => toggleColumn(index, cb.checked));
            row.appendChild(cb);
            row.appendChild(lbl);
            checkboxesContainer.appendChild(row);
        });
    }

    function toggleColumn(index, isVisible) {
        const th = table.querySelector(`thead tr th:nth-child(${index + 1})`);
        if (th) th.style.display = isVisible ? "" : "none";
        const rows = table.querySelectorAll("tbody tr");
        rows.forEach(row => {
            const cell = row.cells[index];
            if (cell) cell.style.display = isVisible ? "" : "none";
        });
    }

    colBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        const isHidden = panel.style.display === "none";
        panel.style.display = isHidden ? "block" : "none";
        if (isHidden) buildColumnList();
    });

    document.addEventListener("click", (e) => {
        if (!panel.contains(e.target) && !colBtn.contains(e.target)) {
            panel.style.display = "none";
        }
    });

    selectAllBtn?.addEventListener("click", () => {
        checkboxesContainer.querySelectorAll("input[type='checkbox']").forEach(cb => {
            cb.checked = true;
            toggleColumn(parseInt(cb.dataset.colIndex), true);
        });
    });

    deselectAllBtn?.addEventListener("click", () => {
        checkboxesContainer.querySelectorAll("input[type='checkbox']").forEach(cb => {
            cb.checked = false;
            toggleColumn(parseInt(cb.dataset.colIndex), false);
        });
    });

    buildColumnList();
})();

function getSelectedColumnNames() {
    let selected = [];
    if (typeof allColumns !== 'undefined' && allColumns.length > 0) {
        selected.push(allColumns[0]);
    }
    document.querySelectorAll(".col-visibility-checkbox").forEach(cb => {
        if (cb.checked) {
            let index = parseInt(cb.dataset.colIndex, 10);
            if (typeof allColumns !== 'undefined') {
                selected.push(allColumns[index]);
            }
        }
    });
    return selected;
}


// ============================================================
// 6. GENERIC / EXTRA COLUMN NOTES
// ============================================================

const extraNoteColumns = [
  "name_of_petitioner",
  "name_of_respondent",
  "place_of_suit_forum",
  "district",
  "financial_claim_inr",
  "amt_decreed_by_court_inr",
  "amt_claimed_by_pil_inr",
  "amt_deposited_with_court_inr",
  "ca_award",
  "brief_summary_of_facts",
  "current_status",
  "last_hearing_date",
  "details_of_proceeding_on_lhd",
  "next_date_of_hearing",
  "plaint_petition",
  "reply_counter",
  "disposed",
  "responsibility",
  "case_cnr_number",
  "remarks",
  "advocates",
  "letter_of_engagement",
  "due_diligence_report",
  "dd_due_dates"
];

function normalizeHeaderText(s) {
  return (s || "").toString().trim().toLowerCase().replace(/\s+/g, "_");
}

function detectExtraNoteColumnIndexes() {
  const headerCells = Array.from(document.querySelectorAll("#editable-table thead th"));
  const headerNames = headerCells.map(h => {
     let text = h.childNodes[0] && h.childNodes[0].nodeType === 3 
                ? h.childNodes[0].textContent.trim() 
                : h.innerText.trim();
     return normalizeHeaderText(text);
  });
  
  const detected = []; 

  extraNoteColumns.forEach(name => {
    // Exact match search in normalized headers
    const idx = headerNames.findIndex(h => h === name || h.includes(name));
    if (idx !== -1) detected.push({ name, index: idx });
  });

  return detected;
}

function saveGenericNote(rowId, columnName, note) {
  return fetch("/update_generic_note", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ row_id: rowId, column_name: columnName, note: note })
  })
  .then(res => res.json());
}

function addNotesToExtraColumns() {
  // Only Superadmin can edit/see these specific cell notes (Remove check if everyone should see)
  if (typeof userRole === "undefined" || userRole !== "superadmin") return;

  const table = document.getElementById("editable-table");
  if (!table) return;

  const detected = detectExtraNoteColumnIndexes();
  if (!detected.length) return;

  const rows = Array.from(table.querySelectorAll("tbody tr"));
  
  rows.forEach(row => {
    const rowId = row.getAttribute("data-db-id"); // Corresponds to sr_no
    if (!rowId) return;

    detected.forEach(col => {
      const cell = row.cells[col.index];
      if (!cell) return;

      // Prevent duplicates
      if (cell.querySelector(".cell-note")) return;

      // Retrieve data if loaded from server
      const existingNote = row.getAttribute(`data-note-${col.name}`) || "";
      const createdDate = row.getAttribute(`data-created-${col.name}`) || "";

      // Create Icon
      const noteIcon = document.createElement("span");
      noteIcon.className = "cell-note";
      noteIcon.setAttribute("data-note", existingNote);
      noteIcon.setAttribute("contenteditable", "false");
      noteIcon.style.marginLeft = "5px";
      noteIcon.style.cursor = "pointer";

      const i = document.createElement("i");
      i.className = "fas fa-comment-dots";
      noteIcon.appendChild(i);

      // Color and Tooltip logic
      if (existingNote && existingNote.trim() !== "") {
        noteIcon.style.color = "#007bff"; // Blue if note exists
        noteIcon.title = `${existingNote}\n\nCreated: ${createdDate}`;
      } else {
        noteIcon.style.color = "#999"; // Very light gray if empty (less intrusive)
        noteIcon.title = "Click to add note";
      }

      cell.style.position = "relative";
      cell.appendChild(noteIcon);

      // Click Event
      noteIcon.addEventListener("click", (e) => {
        e.stopPropagation();
        const cur = noteIcon.getAttribute("data-note") || "";
        const newNote = prompt(`Note for ${col.name.replace(/_/g, " ")}:`, cur);
        
        if (newNote === null) return; // Cancelled

        const trimmedNote = newNote.trim();
        
        // Optimistic UI Update
        noteIcon.setAttribute("data-note", trimmedNote);
        noteIcon.style.color = trimmedNote ? "#007bff" : "#999";
        noteIcon.title = trimmedNote ? `${trimmedNote}\n(Saving...)` : "Click to add note";

        saveGenericNote(rowId, col.name, trimmedNote)
          .then(res => {
            if(res.success) {
               console.log("Note Saved");
               noteIcon.title = trimmedNote ? `${trimmedNote}\n\nJust Now` : "Click to add note";
            } else {
               alert("Error saving note");
            }
          });
      });
    });
  });
}

function loadAllGenericNotesAndAttach() {
  fetch("/get_all_column_notes")
    .then(res => res.json())
    .then(data => {
      const table = document.getElementById("editable-table");
      if (!table) return;

      const rows = Array.from(table.querySelectorAll("tbody tr"));

      rows.forEach(row => {
        const rowId = row.getAttribute("data-db-id");
        if (!rowId || !data[rowId]) return;

        const rowNotes = data[rowId];

        // Attach data attributes to the row for the UI builder to find later
        Object.keys(rowNotes).forEach(colName => {
          const noteObj = rowNotes[colName];
          row.setAttribute(`data-note-${colName}`, noteObj.note);
          row.setAttribute(`data-created-${colName}`, noteObj.created_at);
        });
      });

      // Once data is attached to rows, draw the icons
      addNotesToExtraColumns();
    })
    .catch(err => console.error("Error loading extra notes:", err));
}

// INITIALIZATION
document.addEventListener("DOMContentLoaded", () => {
    // Load these extra notes after page load
    setTimeout(loadAllGenericNotesAndAttach, 500); 
});




