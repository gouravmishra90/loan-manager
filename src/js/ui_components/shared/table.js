/**
 * Shared sortable table component.
 * Renders a data table with clickable column headers for sorting.
 * Emits a 'sort-change' custom event on header click.
 */

/**
 * Render a sortable data table.
 * @param {HTMLElement} containerEl - Container element to render into
 * @param {Array<{key: string, label: string}>} columns - Column definitions
 * @param {Array<object>} rows - Data rows (each row is an object with keys matching column.key)
 * @param {object} options - Optional settings
 * @param {string} options.sortBy - Currently sorted column key
 * @param {string} options.sortDir - Current sort direction ('asc' or 'desc')
 * @param {Function} options.onRowClick - Callback when a row is clicked (receives row data)
 * @param {Function} options.renderCell - Custom cell renderer (column, value, row) => string
 */
export function renderTable(containerEl, columns, rows, options = {}) {
    if (!containerEl) return;

    const { sortBy, sortDir, onRowClick, renderCell } = options;

    const table = document.createElement('table');
    table.className = 'table table-striped';

    // ── Header ──────────────────────────────────────────────────
    const thead = document.createElement('thead');
    const headerRow = document.createElement('tr');

    columns.forEach(col => {
        const th = document.createElement('th');
        th.textContent = col.label;
        th.style.cursor = 'pointer';
        th.dataset.column = col.key;

        // Show sort indicator
        if (sortBy === col.key) {
            const arrow = sortDir === 'asc' ? ' ▲' : ' ▼';
            th.textContent += arrow;
            th.classList.add('sorted');
        }

        // Click handler for sorting
        th.addEventListener('click', () => {
            let newDir = 'asc';
            if (sortBy === col.key && sortDir === 'asc') {
                newDir = 'desc';
            }

            // Dispatch custom event
            containerEl.dispatchEvent(new CustomEvent('sort-change', {
                detail: { column: col.key, direction: newDir },
                bubbles: true,
            }));
        });

        headerRow.appendChild(th);
    });

    thead.appendChild(headerRow);
    table.appendChild(thead);

    // ── Body ────────────────────────────────────────────────────
    const tbody = document.createElement('tbody');

    if (rows.length === 0) {
        const emptyRow = document.createElement('tr');
        const emptyCell = document.createElement('td');
        emptyCell.colSpan = columns.length;
        emptyCell.className = 'text-center';
        emptyCell.style.padding = 'var(--space-8)';
        emptyCell.textContent = 'No data available';
        emptyRow.appendChild(emptyCell);
        tbody.appendChild(emptyRow);
    } else {
        rows.forEach(row => {
            const tr = document.createElement('tr');

            if (onRowClick) {
                tr.style.cursor = 'pointer';
                tr.addEventListener('click', () => onRowClick(row));
            }

            columns.forEach(col => {
                const td = document.createElement('td');
                const value = row[col.key] ?? '';

                if (renderCell) {
                    td.innerHTML = renderCell(col, value, row);
                } else {
                    td.textContent = String(value);
                }

                tr.appendChild(td);
            });

            tbody.appendChild(tr);
        });
    }

    table.appendChild(tbody);

    // Replace container contents
    containerEl.innerHTML = '';
    containerEl.appendChild(table);
}
