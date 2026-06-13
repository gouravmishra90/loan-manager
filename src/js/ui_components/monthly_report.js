/**
 * Monthly Report Component.
 * Renders a "View Monthly Report" button (PORTFOLIO_MANAGER only),
 * fetches period-level projection data, and displays it in a table
 * with export options for Excel and PDF.
 */
import { getMonthlyProjection, exportMonthlyProjectionXLSX, exportMonthlyProjectionPDF } from '../api_client/reports.js';
import { formatCurrency } from '../utils/formatters.js';

const REPORT_COLUMNS = [
    { key: 'period_start', label: 'Start Date' },
    { key: 'period_end', label: 'End Date' },
    { key: 'opening_balance', label: 'Opening Balance' },
    { key: 'principal_change', label: 'Principal Change' },
    { key: 'balance_after_event', label: 'Balance After Event' },
    { key: 'days', label: 'Days' },
    { key: 'interest_accrued', label: 'Interest Accrued' },
    { key: 'closing_balance', label: 'Closing Balance' },
    { key: 'event_type', label: 'Event Type' },
];

/**
 * Render the monthly report section on the borrower portfolio page.
 * Only visible for PORTFOLIO_MANAGER role.
 *
 * @param {HTMLElement} containerEl - The container element to render into
 * @param {number|string} borrowerId - The borrower ID
 * @param {string} userRole - The authenticated user's role
 */
export function renderMonthlyReportSection(containerEl, borrowerId, userRole) {
    if (userRole !== 'PORTFOLIO_MANAGER' && userRole !== 'ADMIN') {
        return;
    }

    const sectionEl = document.createElement('div');
    sectionEl.className = 'card';
    sectionEl.style.marginTop = 'var(--space-6)';
    sectionEl.innerHTML = `
        <div class="card-header" style="display: flex; align-items: center; justify-content: space-between;">
            <h3 style="margin:0;">Monthly Projection Report</h3>
            <button id="view-monthly-report-btn" class="btn btn-primary btn-sm">View Monthly Report</button>
        </div>
        <div id="monthly-report-content" style="display:none;">
            <div id="monthly-report-loading" style="text-align:center; padding: var(--space-4); display:none;">
                Loading report...
            </div>
            <div id="monthly-report-error" style="padding: var(--space-4); display:none;"></div>
            <div id="monthly-report-table-container" style="display:none;">
                <div class="card-body" style="display: flex; gap: var(--space-2); margin-bottom: var(--space-4);">
                    <button id="export-excel-btn" class="btn btn-secondary btn-sm">Export to Excel</button>
                    <button id="export-pdf-btn" class="btn btn-secondary btn-sm">Export to PDF</button>
                </div>
                <div class="card-body" style="overflow-x: auto;">
                    <table id="monthly-report-table" class="table" style="width: 100%; min-width: 1000px;">
                        <thead></thead>
                        <tbody></tbody>
                    </table>
                </div>
            </div>
        </div>
    `;

    containerEl.appendChild(sectionEl);

    const viewBtn = sectionEl.querySelector('#view-monthly-report-btn');
    const contentEl = sectionEl.querySelector('#monthly-report-content');
    const loadingEl = sectionEl.querySelector('#monthly-report-loading');
    const errorEl = sectionEl.querySelector('#monthly-report-error');
    const tableContainerEl = sectionEl.querySelector('#monthly-report-table-container');
    const exportExcelBtn = sectionEl.querySelector('#export-excel-btn');
    const exportPdfBtn = sectionEl.querySelector('#export-pdf-btn');

    viewBtn.addEventListener('click', async () => {
        contentEl.style.display = 'block';
        loadingEl.style.display = 'block';
        errorEl.style.display = 'none';
        tableContainerEl.style.display = 'none';
        viewBtn.disabled = true;

        const { data, error } = await getMonthlyProjection(borrowerId);

        loadingEl.style.display = 'none';
        viewBtn.disabled = false;

        if (error) {
            errorEl.style.display = 'block';
            const message = error.message || error.detail || 'Failed to load report.';
            // Handle no-active-loans case
            if (error.code === 'VALIDATION_ERROR' || (message && message.toLowerCase().includes('no active loans'))) {
                errorEl.innerHTML = `<p style="color: var(--color-gray-600); text-align: center;">No active loans exist for this borrower. A monthly projection report cannot be generated.</p>`;
            } else {
                errorEl.innerHTML = `<p style="color: var(--color-danger); text-align: center;">${message}</p>`;
            }
            return;
        }

        if (!data || !Array.isArray(data) || data.length === 0) {
            errorEl.style.display = 'block';
            errorEl.innerHTML = `<p style="color: var(--color-gray-600); text-align: center;">No projection data available for this borrower yet.</p>`;
            return;
        }

        tableContainerEl.style.display = 'block';
        renderReportTable(sectionEl.querySelector('#monthly-report-table'), data);
    });

    exportExcelBtn.addEventListener('click', () => {
        exportMonthlyProjectionXLSX(borrowerId);
    });

    exportPdfBtn.addEventListener('click', () => {
        exportMonthlyProjectionPDF(borrowerId);
    });
}

/**
 * Render the period projection data into the table element.
 * @param {HTMLTableElement} tableEl - The table element
 * @param {Array} rows - Array of period projection row objects
 */
function renderReportTable(tableEl, rows) {
    const thead = tableEl.querySelector('thead');
    const tbody = tableEl.querySelector('tbody');

    // Render header
    thead.innerHTML = `
        <tr>
            ${REPORT_COLUMNS.map(col => `<th>${col.label}</th>`).join('')}
        </tr>
    `;

    // Render body
    tbody.innerHTML = rows.map(row => `
        <tr>
            ${REPORT_COLUMNS.map(col => `<td>${formatCell(col.key, row[col.key])}</td>`).join('')}
        </tr>
    `).join('');
}

/**
 * Format a cell value based on column key.
 * @param {string} key - The column key
 * @param {*} value - The cell value
 * @returns {string} Formatted display string
 */
function formatCell(key, value) {
    if (value === null || value === undefined) return '—';

    switch (key) {
        case 'period_start':
        case 'period_end':
            // Format ISO date (YYYY-MM-DD) to DD/MM/YYYY
            if (value && value.length === 10) {
                const parts = value.split('-');
                return `${parts[2]}/${parts[1]}/${parts[0]}`;
            }
            return String(value);
        case 'principal_change': {
            const num = typeof value === 'string' ? parseFloat(value) : value;
            if (isNaN(num) || num === 0) return formatCurrency(0);
            if (num > 0) return '+' + formatCurrency(num);
            return '−' + formatCurrency(Math.abs(num));
        }
        case 'opening_balance':
        case 'balance_after_event':
        case 'interest_accrued':
        case 'closing_balance':
            return formatCurrency(value);
        case 'days':
            return String(value);
        case 'event_type':
            return String(value);
        default:
            return String(value);
    }
}
