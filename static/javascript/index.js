// Function to get filtered table data
function getFilteredTableData() {
  console.log("Getting filtered table data...");
  const visibleRows = document.querySelectorAll(
    "#editable-table tbody tr:not([style*='display: none'])"
  );

  const filteredData = [];

  visibleRows.forEach((row, rowIndex) => {
    const rowData = {};
    const cells = row.querySelectorAll("td");

    allColumns.forEach((colName, index) => {
      if (!cells[index]) return;

      if (index === 0) {
        rowData[colName] = cells[index].innerText.trim();
        return;
      }

      const lowerCol = colName.toLowerCase().trim();

      if (
        lowerCol === "last_hearing_date" ||
        lowerCol === "last hearing date" ||
        lowerCol === "next_date_of_hearing" ||
        lowerCol === "next date of hearing" ||
        lowerCol === "dd_due_dates" ||
        lowerCol === "due diligence due dates"
      ) {
        let dateInput = cells[index].querySelector("input[type='date']");
        rowData[colName] = dateInput && dateInput.value ? dateInput.value : "";
      } else if (
        lowerCol === "open / close" ||
        lowerCol === "open_close" ||
        lowerCol === "by_and_against" ||
        lowerCol === "state" ||
        lowerCol === "court" ||
        lowerCol === "classification" ||
        lowerCol === "risk_category"
      ) {
        let select = cells[index].querySelector("select");
        rowData[colName] = select
          ? select.value.trim()
          : cells[index].innerText.trim();
      } else {
        const cellClone = cells[index].cloneNode(true);
        const noteIcon = cellClone.querySelector(".cell-note");
        if (noteIcon) cellClone.removeChild(noteIcon);
        let textValue = cellClone.innerText.trim();
        rowData[colName] = textValue;
      }
    });

    if (Object.keys(rowData).length > 0) {
      filteredData.push(rowData);
    }
  });

  return filteredData;
}

// Download filtered PDF
function downloadFilteredPDF() {
  const filteredData = getFilteredTableData();

  if (filteredData.length === 0) {
    alert("No data to download. Please adjust your filters.");
    return;
  }

  const downloadBtn = document.getElementById("downloadPDFBtn");
  if (!downloadBtn) return;

  const originalText = downloadBtn.innerHTML;
  downloadBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Generating PDF...';
  downloadBtn.disabled = true;

  const selectedCols = typeof getSelectedColumnNames === "function" ? getSelectedColumnNames() : allColumns;

  fetch("/download_filtered_pdf", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      filtered_data: filteredData,
      selected_columns: selectedCols
    }),

  })
    .then((response) => {
      if (!response.ok) throw new Error("PDF generation failed");
      return response.blob();
    })
    .then((blob) => {
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "Litigation_Master_Sheet_Filtered.pdf";
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);

      downloadBtn.innerHTML = originalText;
      downloadBtn.disabled = false;
    })
    .catch((error) => {
      console.error(error);
      alert("Error generating PDF: " + error.message);
      downloadBtn.innerHTML = originalText;
      downloadBtn.disabled = false;
    });
}

// Download Excel
function downloadFilteredExcel() {
  const filteredData = getFilteredTableData();

  if (!filteredData || filteredData.length === 0) {
    alert("No data to export!");
    return;
  }

  const selectedCols = typeof getSelectedColumnNames === "function" ? getSelectedColumnNames() : allColumns;

  fetch("/download_filtered_excel", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      filtered_data: filteredData,
      selected_columns: selectedCols
    }),
  })
    .then((response) => {
      if (!response.ok) throw new Error("Network error");
      return response.blob();
    })
    .then((blob) => {
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "Litigation_Master_Sheet_Filtered.xlsx";
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    })
    .catch((err) => {
      console.error(err);
      alert("Error downloading Excel file.");
    });
}


// -------------------- Add Row --------------------
document.getElementById("addRowButton")?.addEventListener("click", function () {

  // 1. VALIDATION: Check if any column is hidden
  // We check for any checkbox in the column selector that is NOT checked.
  const uncheckedColumns = document.querySelectorAll(".col-visibility-checkbox:not(:checked)");

  if (uncheckedColumns.length > 0) {
    alert("Please First Select All Columns In Select Column Dropdown, Then Add A New Row....!");
    return; // Stop the function here so no row is added
  }

  // 2. EXISTING LOGIC: If all columns are selected, proceed to add row
  const tableBody = document.querySelector("tbody");
  const headerCells = Array.from(document.querySelectorAll("thead th"));
  const newRow = document.createElement("tr");

  const lastRow = tableBody.querySelector("tr:last-child");
  const lastSrNo = lastRow ? parseInt(lastRow.cells[0].innerText) || 0 : 0;
  const newSrNo = lastSrNo + 1;

  const cells = [];

  headerCells.forEach((th, index) => {
    let colName = th.innerText.trim();
    if (th.childNodes.length > 0 && th.childNodes[0].nodeType === 3) {
      colName = th.childNodes[0].textContent.trim();
    } else {
      colName = th.innerText.replace("Select All", "").replace("Deselect All", "").trim();
    }
    colName = colName.toLowerCase().replace(/\s+/g, " ");

    const isActionCol = th.classList.contains("action-col") || colName === "action";

    if (index === 0) {
      cells.push(`<td contenteditable="false" class="sr-no-col">${newSrNo}</td>`);
      return;
    }

    if (isActionCol && userRole === "superadmin") {
      const isModifyMode = th.style.display !== "none";
      const displayStyle = isModifyMode ? "" : "style='display:none;'";
      cells.push(`
        <td class="action-col" ${displayStyle}>
             <button class="btn btn-sm btn-danger delete-btn" type="button" onclick="this.closest('tr').remove(); renumberRows(); alert('Record deleted successfully');">
            <i class="fas fa-trash"></i>
          </button>
        </td>
      `);
      return;
    }

    if (
      (colName.includes("last hearing date") && !colName.includes("details")) ||
      colName.includes("next date of hearing") ||
      colName.includes("due diligence due date") ||
      colName.includes("dd_due_dates")
    ) {
      if (userRole === "superadmin") {
        cells.push(`<td class="text-wrap"><input type="date" class="date-input" /></td>`);
      } else {
        cells.push(`<td class="text-wrap">-</td>`);
      }
      return;
    }

    if (colName.includes("open / close") || colName.includes("open_close")) {
      cells.push(`
        <td contenteditable="false">
          <select class="form-control" required>
            <option value="">Select</option>
            <option value="Open">Open</option>
            <option value="Close">Close</option>
            <option value="Open MH-High Court">Open MH-High Court</option>
          </select>
        </td>
      `);
      return;
    }

    if (indianNumberColumns.includes(colName)) {
      cells.push(`<td contenteditable="true" class="indian-number"></td>`);
      return;
    }

    cells.push(`<td contenteditable="true"></td>`);
  });

  newRow.innerHTML = cells.join("");
  tableBody.appendChild(newRow);
  applyIndianNumberFormatting();
});

// -------------------- VALIDATION --------------------
function validateAllOpenClose(showAlert = true) {
  const table = document.getElementById("editable-table");
  if (!table) return true;

  const openCloseColumnIndex = allColumns.findIndex(col =>
    col.toLowerCase().trim() === "open_close" ||
    col.toLowerCase().trim() === "open / close"
  );

  const tbodyRows = table.querySelectorAll("tbody tr");

  for (let r = 0; r < tbodyRows.length; r++) {
    const row = tbodyRows[r];
    let openCloseCell = null;

    if (openCloseColumnIndex !== -1) {
      openCloseCell = row.cells[openCloseColumnIndex] || null;
    }

    if (!openCloseCell) {
      openCloseCell = row.querySelector("td.open-close") || null;
    }

    if (!openCloseCell) continue;

    const sel = openCloseCell.querySelector("select");
    const value = sel ? sel.value.trim() : "";

    if (sel && !value) {
      if (sel) {
        sel.classList.add("invalid-select");
        try { sel.focus(); } catch (e) { }
      }
      if (showAlert) {
        alert("Please select Open / Close status for the highlighted row before saving.");
      }
      return false;
    }
    if (sel) sel.classList.remove("invalid-select");
  }
  return true;
}

// -------------------- SAVE FUNCTION WITH EMPTY CELL HANDLER --------------------
function saveLogisticsData() {
  if (!validateAllOpenClose(true)) return;

  showConfirmationPopup(() => {
    try {
      const caseNoColumnIndex = allColumns.findIndex(col => {
        const c = col.toLowerCase().trim();
        return c.includes("case no") || c.includes("case_no");
      });

      let tableRows = document.querySelectorAll("tbody tr");
      let dataToSave = [];

      tableRows.forEach((row) => {
        let cells = row.querySelectorAll("td");
        let rowData = {};

        allColumns.forEach((colName, index) => {
          if (index === 0) return;
          if (!cells[index]) return;

          if (
            colName === "last_hearing_date" ||
            colName === "next_date_of_hearing" ||
            colName === "dd_due_dates"
          ) {
            let dateInput = cells[index].querySelector("input[type='date']");
            let dateValue = dateInput && dateInput.value ? dateInput.value : "";
            rowData[colName] = dateValue || "-"; // Add dash if empty
          } else if (
            colName === "open_close" ||
            colName === "by_and_against" ||
            colName === "state" ||
            colName === "court" ||
            colName === "classification" ||
            colName === "risk_category"
          ) {
            let select = cells[index].querySelector("select");
            let selectValue = select ? select.value.trim() : cells[index].innerText.trim();
            rowData[colName] = selectValue || "-"; // Add dash if empty
          } else {
            const cellClone = cells[index].cloneNode(true);
            const noteIcon = cellClone.querySelector(".cell-note");
            if (noteIcon) cellClone.removeChild(noteIcon);
            let textValue = cellClone.innerText.trim().replace(/,/g, "");
            rowData[colName] = textValue || "-"; // Add dash if empty
          }
        });

        // Handle Case Note
        if (caseNoColumnIndex !== -1 && cells[caseNoColumnIndex]) {
          const noteIcon = cells[caseNoColumnIndex].querySelector(".cell-note");
          if (noteIcon) {
            rowData["case_no_note"] = noteIcon.getAttribute("data-note") || "";
          }
        }

        if (Object.keys(rowData).length > 0) dataToSave.push(rowData);
      });

      fetch("/save_material_data", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(dataToSave),
      })
        .then((response) => response.json())
        .then((data) => {
          showPopup(data.message, data.success);
          if (data.success) {
            // After successful save, update UI to show dashes in empty cells
            updateEmptyCellsWithDash();
            
            const table = document.getElementById("editable-table");
            if (typeof addNotesToCaseNoCells === 'function' && caseNoColumnIndex !== -1) {
              addNotesToCaseNoCells(table, caseNoColumnIndex);
            }
          }
        })
        .catch((err) => {
          console.error(err);
          showPopup("Error saving data!", false);
        });
    } catch (e) {
      console.error("CRITICAL SAVE ERROR:", e);
      alert("A critical error occurred while saving: " + e.message + "\nCheck console for details.");
    }
  });
}

// -------------------- UPDATE EMPTY CELLS WITH DASH --------------------
function updateEmptyCellsWithDash() {
  const tableRows = document.querySelectorAll("#editable-table tbody tr");
  
  tableRows.forEach((row) => {
    const cells = row.querySelectorAll("td");
    
    cells.forEach((cell, index) => {
      // Skip Sr. No column (index 0)
      if (index === 0) return;
      
      // Skip Action column
      if (cell.classList.contains("action-col")) return;
      
      // Check for date inputs - KEEP THEM, don't replace
      const dateInput = cell.querySelector("input[type='date']");
      if (dateInput) {
        // Keep date inputs as-is, don't convert to dash
        return;
      }
      
      // Check for select dropdowns - KEEP THEM, don't replace
      const select = cell.querySelector("select");
      if (select) {
        // Keep select dropdowns as-is, don't convert to dash
        return;
      }
      
      // For regular text cells (excluding note icons)
      const noteIcon = cell.querySelector(".cell-note");
      let cellText = cell.innerText.trim();
      
      // If note icon exists, get text without it
      if (noteIcon) {
        const cellClone = cell.cloneNode(true);
        const clonedIcon = cellClone.querySelector(".cell-note");
        if (clonedIcon) cellClone.removeChild(clonedIcon);
        cellText = cellClone.innerText.trim();
      }
      
      // Replace empty cells with dash (only for regular text cells)
      if (!cellText || cellText === "" || cellText === "None" || cellText === "null" || cellText === "NULL") {
        if (noteIcon) {
          // Preserve the note icon
          cell.innerHTML = "-";
          cell.appendChild(noteIcon);
        } else {
          cell.innerHTML = "-";
        }
      }
    });
  });
  
  console.log("Empty cells updated with dashes");
}

// -------------------- CALL ON PAGE LOAD --------------------
// Add this to run when page loads to handle existing empty cells
document.addEventListener("DOMContentLoaded", function() {
  setTimeout(updateEmptyCellsWithDash, 500);
});

function renumberRows() {
  const srNoCells = document.querySelectorAll(".sr-no-col");
  srNoCells.forEach((cell, index) => {
    cell.innerText = index + 1;
  });
}

// -------------------- Modify Button --------------------
document.querySelector(".modify-btn")?.addEventListener("click", function () {
  const table = document.getElementById("editable-table");
  const rows = table.querySelectorAll("tbody tr");
  const actionHeader = table.querySelector("th.action-col");
  if (!actionHeader) return;

  const isCurrentlyVisible = actionHeader.style.display !== "none";
  const newDisplayState = isCurrentlyVisible ? "none" : "";

  table.querySelectorAll(".action-col").forEach((cell) => {
    cell.style.display = newDisplayState;
  });

  rows.forEach((row) => {
    const cells = row.querySelectorAll("td");
    cells.forEach((cell, index) => {
      if (index === 0) {
        cell.setAttribute("contenteditable", "false");
        return;
      }
      const colName = allColumns[index] ? allColumns[index].toLowerCase().trim() : "";
      const isDateColumn =
        colName.includes("last hearing date") ||
        colName.includes("next date of hearing") ||
        colName.includes("due diligence due date");
      const isOpenCloseColumn = colName.includes("open / close");

      if (isDateColumn || isOpenCloseColumn) {
        cell.setAttribute("contenteditable", "false");
      } else if (userRole === "superadmin") {
        cell.setAttribute("contenteditable", "true");
      } else if (userRole === "admin" && editableColumns.includes(allColumns[index])) {
        cell.setAttribute("contenteditable", "true");
      } else {
        cell.setAttribute("contenteditable", "false");
      }
    });
  });
});

// -------------------- Popups --------------------
function showConfirmationPopup(confirmCallback) {
  if (document.querySelector(".confirmation-popup")) return;
  const popup = document.createElement("div");
  popup.className = "confirmation-popup";
  popup.innerHTML = `
    <p>Are you sure you want to save the modified data?</p>
    <div class="confirmation-buttons">
      <button class="confirm-btn yes-btn">Yes</button>
      <button class="confirm-btn no-btn">No</button>
    </div>`;
  document.body.appendChild(popup);

  popup.querySelector(".yes-btn").onclick = () => {
    confirmCallback();
    popup.remove();
  };

  popup.querySelector(".no-btn").onclick = () => popup.remove();
}

function showPopup(message, isSuccess = false) {
  const existingPopup = document.querySelector(".popup");
  if (existingPopup) existingPopup.remove();
  const popup = document.createElement("div");
  popup.textContent = message;
  popup.className = isSuccess ? "popup success" : "popup error";
  document.body.appendChild(popup);
  setTimeout(() => popup.remove(), 3000);
}

document.querySelector(".save-btn")?.addEventListener("click", () => saveLogisticsData());

// -------------------- Indian Number Formatting --------------------
const indianNumberColumns = [
  "financial_claim_inr",
  "amt_decreed_by_court_inr",
  "amt_claimed_by_pil_inr",
  "amt_deposited_with_court_inr",
];

function formatIndianNumber(value) {
  if (!value) return "";
  value = value.toString().replace(/\D/g, "");
  let intPart = value;
  if (intPart.length <= 3) return intPart;
  let lastThree = intPart.slice(-3);
  let other = intPart.slice(0, -3);
  other = other.replace(/\B(?=(\d{2})+(?!\d))/g, ",");
  return other + "," + lastThree;
}

function applyIndianNumberFormatting() {
  document.querySelectorAll("tbody tr").forEach((row) => {
    allColumns.forEach((colName, index) => {
      if (!indianNumberColumns.includes(colName)) return;
      const cell = row.cells[index];
      if (!cell) return;
      cell.classList.add("indian-number");
      let initial = cell.innerText;
      initial = initial.replace(/\.\d+/g, "").replace(/\D/g, "");
      cell.innerText = formatIndianNumber(initial);
      cell.addEventListener("input", (e) => {
        let sel = window.getSelection();
        let raw = cell.innerText.replace(/\.\d+/g, "").replace(/\D/g, "");
        let formatted = formatIndianNumber(raw);
        cell.innerText = formatted;
        let range = document.createRange();
        range.setStart(cell.childNodes[0] || cell, formatted.length);
        range.collapse(true);
        sel.removeAllRanges();
        sel.addRange(range);
      });
    });
  });
}
applyIndianNumberFormatting();
document.getElementById("addRowButton")?.addEventListener("click", function () {
  setTimeout(applyIndianNumberFormatting, 200);
});

// -------------------- Initialize Date Inputs --------------------
function initializeDateInputs() {
  if (userRole !== "superadmin") return;

  const tableRows = document.querySelectorAll("tbody tr");

  tableRows.forEach((row) => {
    allColumns.forEach((colName, index) => {
      const lowerCol = colName.toLowerCase().trim();

      // Identify date columns
      if (
        lowerCol === "last_hearing_date" ||
        lowerCol === "next_date_of_hearing" ||
        lowerCol === "dd_due_dates" ||
        lowerCol.includes("last hearing date") ||
        lowerCol.includes("next date of hearing") ||
        lowerCol.includes("due diligence due date")
      ) {
        const cell = row.cells[index];
        if (!cell) return;

        // Read existing date text
        let existingValue = cell.innerText.trim();
        let formattedDate = existingValue;

        // Convert dd-mm-yyyy -> yyyy-mm-dd for input type="date"
        if (existingValue.includes("-") || existingValue.includes("/")) {
          const sep = existingValue.includes("-") ? "-" : "/";
          const parts = existingValue.split(sep);
          if (parts.length === 3 && parts[2].length === 4) {
            formattedDate = `${parts[2]}-${parts[1]}-${parts[0]}`;
          }
        }

        // Insert date input + make cell NON editable
        cell.innerHTML = `
          <input 
            type="date" 
            class="date-input" 
            value="${formattedDate}" 
            tabindex="-1" 
          />
        `;

        // Prevent typing inside the cell
        cell.contentEditable = "false";

        // Prevent edit/cursor on container cell
        cell.addEventListener("mousedown", (e) => {
          e.stopPropagation(); // stop parent cell editing system
        });
      }
    });
  });
}


// -------------------- Initialize Open/Close Dropdowns --------------------
function initializeOpenCloseDropdowns() {
  const tableRows = document.querySelectorAll("tbody tr");
  tableRows.forEach((row) => {
    allColumns.forEach((colName, index) => {
      const lowerCol = colName.toLowerCase().trim();
      if (lowerCol === "open / close" || lowerCol === "open_close") {
        const cell = row.cells[index];
        if (!cell) return;
        const existingValue = cell.innerText.trim();
        if (userRole === "superadmin") {
          cell.innerHTML = `
            <td class="open-close">
              <select class="form-control open-close-select" required>
                <option value="">Select</option>
                <option value="Open" ${existingValue === "Open" ? "selected" : ""}>Open</option>
                <option value="Close" ${existingValue === "Close" ? "selected" : ""}>Close</option>
                <option value="Open MH-High Court" ${existingValue === "Open MH-High Court" ? "selected" : ""}>Open MH-High Court</option>
              </select>
            </td>
          `;
        } else {
          cell.setAttribute("data-status", existingValue);
          cell.textContent = existingValue || "-";
        }
      }
    });
  });
}


// -------------------- Search --------------------
function debounce(fn, delay) {
  let timeout;
  return function (...args) {
    clearTimeout(timeout);
    timeout = setTimeout(() => fn.apply(this, args), delay);
  };
}

const tableRows = [...document.querySelectorAll("#editable-table tr")].slice(1);
const rowCache = tableRows.map(row => {
  const cells = [...row.querySelectorAll("td")];
  const text = cells
    .filter(td => !td.querySelector("select, input, button"))
    .map(c => c.innerText.toLowerCase())
    .join(" ");
  return { row, cells, text };
});

// -------------------- INITIAL COUNTS --------------------
(function setInitialCounts() {
  try {
    const totalSpan = document.getElementById("totalRecords");
    const openCloseSpan = document.getElementById("openCloseCount");

    // rowCache was created earlier and contains all data rows
    const totalCount = typeof rowCache !== "undefined" ? rowCache.length : document.querySelectorAll("#editable-table tbody tr").length;

    if (totalSpan) totalSpan.innerText = `Total Records: ${totalCount}`;
    if (openCloseSpan) openCloseSpan.innerText = 0;
  } catch (err) {
    console.warn("Could not set initial counts:", err);
  }
})();

function runSearch() {
  const input = document.getElementById("globalSearch").value.toLowerCase().trim();
  let visibleCount = 0;

  rowCache.forEach(({ row, cells, text }) => {
    // Determine if this row matches the search query
    const matches = input === "" || text.includes(input);

    // Show/hide row
    row.style.display = matches ? "" : "none";

    // Highlight occurrences (existing logic)
    cells.forEach(cell => {
      if (cell.querySelector("select, input, button")) return;
      const originalText = cell.innerText;
      if (input === "") {
        cell.innerHTML = originalText;
      } else {
        const safeRegex = new RegExp(`(${input.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, "gi");
        cell.innerHTML = originalText.replace(safeRegex, `<span class="highlight">$1</span>`);
      }
    });

    if (matches) visibleCount++;
  });

  // Update counters
  const totalSpan = document.getElementById("totalRecords");

  // ✅ FIXED: Only update "Total Records", DO NOT touch "openCloseCount" (Total Filtered Records)
  if (totalSpan) totalSpan.innerText = `Total Records: ${visibleCount}`;
}


document.getElementById("globalSearch")?.addEventListener("keyup", debounce(runSearch, 300));



// -------------------- Expandable Cells --------------------
function makeExpandableCells() {
  const targetColumns = ["Brief Summary of Facts", "Plaint / Petition"];
  const table = document.getElementById("editable-table");
  if (!table) return;

  const headers = [...table.querySelectorAll("thead th")];

  let targetIndexes = headers
    .map((th, index) => targetColumns.includes(th.innerText.trim()) ? index : -1)
    .filter(i => i !== -1);

  table.querySelectorAll("tbody tr").forEach(row => {
    targetIndexes.forEach(index => {
      const cell = row.cells[index];
      if (!cell) return;

      const text = cell.innerText.trim();

      // Only add exp-cell if content is long enough (over ~120 chars)
      if (text.length > 120) {
        cell.classList.add("exp-cell");
        cell.addEventListener("click", () => {
          cell.classList.toggle("show-full");
        });
      }
    });
  });
}

document.addEventListener("DOMContentLoaded", makeExpandableCells);


//-----------------past dates-------

function highlightPastHearingDates() {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  
  const nextHearingIndex = allColumns.findIndex(
    col => col.toLowerCase().trim() === "next_date_of_hearing" || 
           col.toLowerCase().trim() === "next date of hearing"
  );
  
  if (nextHearingIndex === -1) {
    console.warn("Next Date of Hearing column not found");
    return;
  }
  
  const tableRows = document.querySelectorAll('#editable-table tbody tr');
  
  tableRows.forEach(row => {
    const hearingDateCell = row.cells[nextHearingIndex];
    
    if (hearingDateCell) {
      const dateInput = hearingDateCell.querySelector('input[type="date"]');
      const dateValue = dateInput ? dateInput.value : hearingDateCell.textContent.trim();
      
      if (dateValue && dateValue !== '-' && dateValue !== 'N/A' && dateValue !== '') {
        const hearingDate = parseDate(dateValue);
        
        if (hearingDate && hearingDate < today) {
          row.style.backgroundColor = '#ffcccc';
          
          Array.from(row.cells).forEach(cell => {
            cell.style.color = '#cc0000';
            
            const input = cell.querySelector('input[type="date"]');
            if (input) {
              input.style.backgroundColor = '#ffcccc';
              input.style.color = '#cc0000';
            }
            
            const select = cell.querySelector('select');
            if (select) {
              select.style.backgroundColor = '#ffcccc';
              select.style.color = '#cc0000';
            }
          });
        } else {
          row.style.backgroundColor = '';
          
          Array.from(row.cells).forEach(cell => {
            cell.style.color = '';
            
            const input = cell.querySelector('input[type="date"]');
            if (input) {
              input.style.backgroundColor = '';
              input.style.color = '';
            }
            
            const select = cell.querySelector('select');
            if (select) {
              select.style.backgroundColor = '';
              select.style.color = '';
            }
          });
        }
      } else {
        row.style.backgroundColor = '';
        Array.from(row.cells).forEach(cell => {
          cell.style.color = '';
          
          const input = cell.querySelector('input[type="date"]');
          if (input) {
            input.style.backgroundColor = '';
            input.style.color = '';
          }
          
          const select = cell.querySelector('select');
          if (select) {
            select.style.backgroundColor = '';
            select.style.color = '';
          }
        });
      }
    }
  });
}
function parseDate(dateStr) {
  let date;
  
  if (/^\d{4}-\d{2}-\d{2}$/.test(dateStr)) {
    date = new Date(dateStr);
  }
  else if (/^\d{2}[-/]\d{2}[-/]\d{4}$/.test(dateStr)) {
    const parts = dateStr.split(/[-/]/);
    date = new Date(parts[2], parts[1] - 1, parts[0]);
  }
  else if (/^\d{2}[-/]\d{2}[-/]\d{4}$/.test(dateStr)) {
    date = new Date(dateStr);
  }
  else {
    date = new Date(dateStr);
  }
  
  if (date instanceof Date && !isNaN(date)) {
    date.setHours(0, 0, 0, 0);
    return date;
  }
  
  return null;
}

document.addEventListener('DOMContentLoaded', highlightPastHearingDates);

if (typeof module !== 'undefined' && module.exports) {
  module.exports = { highlightPastHearingDates, parseDate };
}

//--------------------- By & Against column ---------------------
function initializeByAndAgainstDropdowns() {
  const tableRows = document.querySelectorAll("tbody tr");
  
  tableRows.forEach((row) => {
    allColumns.forEach((colName, index) => {
      const lowerCol = colName.toLowerCase().trim();

      if (lowerCol === "by & against" || lowerCol === "by_and_against") {
        const cell = row.cells[index];
        if (!cell) return;

        const existingValue = cell.innerText.trim();

        if (userRole === "superadmin") {
          cell.innerHTML = `
            <td class="by-against">
              <select class="form-control by-against-select" required>
                <option value="">Select</option>
                <option value="BY" ${existingValue === "BY" ? "selected" : ""}>BY</option>
                <option value="AGAINST" ${existingValue === "AGAINST" ? "selected" : ""}>AGAINST</option>
              </select>
            </td>
          `;
        } else {
          cell.setAttribute("data-status", existingValue);
          cell.textContent = existingValue || "-";
        }
      }
    });
  });
}

initializeByAndAgainstDropdowns();



