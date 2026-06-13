/**
 * Report view page component.
 * Shows portfolio stats, loan data table with configurable columns, and export options.
 */
import { getPortfolioStats, exportCSV, exportXLSX } from '../api_client/reports.js';
import { listLoans } from '../api_client/loans.js';
import { getReportState, setStats, setReportLoading, getVisibleColumns, subscribeReport } from '../state_management/report_state.js';
import { navigate } from '../router.js';
import { renderTable } from './shared/table.js';
import { formatCurrency, formatDate, formatPercent, formatStatus } from '../utils/formatters.js';
import { displaySuccess, displayGlobalError } from '../utils/error_handler.js';

let unsubscribe = null;
let reportLoans = [];

export async function renderReportView(containerEl) {
    containerEl.innerHTML = `
        <header class="app-header">
            <span class="app-header__title">Loan Management System</span>
            <nav class="app-header__nav">
                <a href="#/" class="app-header__nav-link">Dashboard</a>
                <a href="#/reports" class="app-header__nav-link app-header__nav-link--active">Reports</a>
                <button id="logout-btn" class="btn btn-secondary btn-sm">Logout</button>
            </nav>
        </header>
        <div class="app-layout">
            <main class="app-main">
                <div class="container">
                    <div class="page-header">
                        <h1 class="page-header__title">Reports</h1>
                        <div class="page-header__actions">
                            <button id="customize-cols-btn" class="btn btn-secondary">Customize Columns</button>
                            <button id="load-template-btn" class="btn btn-secondary">Load Template</button>
                            <button id="save-template-btn" class="btn btn-secondary">Save as Template</button>
                            <button id="export-csv-btn" class="btn btn-primary">Export CSV</button>
                            <button id="export-xlsx-btn" class="btn btn-primary">Export Excel</button>
                        </div>
                    </div>
                    <div id="stats-cards" class="grid grid-4" style="margin-bottom:var(--space-8);"></div>
                    <div class="card">
                        <div class="card-header"><h4>Portfolio Data</h4></div>
                        <div class="card-body"><div id="report-table"></div></div>
                    </div>
                </div>
            </main>
        </div>
    `;

    // Logout
    containerEl.querySelector('#logout-btn').addEventListener('click', async () => {
        const { logout } = await import('../api_client/auth.js');
        const { clearAuth } = await import('../state_management/auth_state.js');
        await logout();
        clearAuth();
        navigate('/login');
    });

    // Export buttons
    containerEl.querySelector('#export-csv-btn').addEventListener('click', async () => {
        const cols = getVisibleColumns().map(c => c.key);
        await exportCSV({ columns: cols });
        displaySuccess('CSV exported');
    });
    containerEl.querySelector('#export-xlsx-btn').addEventListener('click', async () => {
        const cols = getVisibleColumns().map(c => c.key);
        await exportXLSX({ columns: cols });
        displaySuccess('Excel exported');
    });

    // Column config button
    containerEl.querySelector('#customize-cols-btn').addEventListener('click', async () => {
        const { openColumnConfig } = await import('./column_config.js');
        openColumnConfig(() => renderReportTable(containerEl));
    });

    // Template buttons
    containerEl.querySelector('#load-template-btn').addEventListener('click', async () => {
        const { openTemplateManager } = await import('./template_manager.js');
        openTemplateManager('load', () => renderReportTable(containerEl));
    });
    containerEl.querySelector('#save-template-btn').addEventListener('click', async () => {
        const { openTemplateManager } = await import('./template_manager.js');
        openTemplateManager('save', () => renderReportTable(containerEl));
    });

    // Subscribe for re-renders
    unsubscribe = subscribeReport(() => renderReportTable(containerEl));

    // Fetch data
    await fetchReportData(containerEl);
}

async function fetchReportData(containerEl) {
    setReportLoading(true);
    const { data: stats } = await getPortfolioStats();
    if (stats) setStats(stats);

    const { data: loansData } = await listLoans({ pageSize: 10000 });
    reportLoans = loansData?.items || [];
    renderReportStats(containerEl);
    renderReportTable(containerEl);
}

function renderReportStats(containerEl) {
    const { portfolioStats } = getReportState();
    const statsEl = containerEl.querySelector('#stats-cards');
    if (!statsEl || !portfolioStats) return;
    statsEl.innerHTML = `
        <div class="card"><div class="card-body">
            <div style="font-size:var(--font-size-sm);color:var(--color-gray-500);">Portfolio Value</div>
            <div style="font-size:var(--font-size-xl);font-weight:var(--font-weight-bold);">${formatCurrency(portfolioStats.total_portfolio_value)}</div>
        </div></div>
        <div class="card"><div class="card-body">
            <div style="font-size:var(--font-size-sm);color:var(--color-gray-500);">Avg Interest Rate</div>
            <div style="font-size:var(--font-size-xl);font-weight:var(--font-weight-bold);">${formatPercent(portfolioStats.average_interest_rate)}</div>
        </div></div>
        <div class="card"><div class="card-body">
            <div style="font-size:var(--font-size-sm);color:var(--color-gray-500);">Active Loans</div>
            <div style="font-size:var(--font-size-xl);font-weight:var(--font-weight-bold);">${portfolioStats.active_loan_count}</div>
        </div></div>
        <div class="card"><div class="card-body">
            <div style="font-size:var(--font-size-sm);color:var(--color-gray-500);">Payments This Period</div>
            <div style="font-size:var(--font-size-xl);font-weight:var(--font-weight-bold);">${formatCurrency(portfolioStats.total_payments_this_period)}</div>
        </div></div>
    `;
}

function renderReportTable(containerEl) {
    const tableEl = containerEl.querySelector('#report-table');
    if (!tableEl) return;
    const columns = getVisibleColumns();
    renderTable(tableEl, columns, reportLoans, {
        renderCell: (col, val) => {
            if (['principal', 'current_balance'].includes(col.key)) return formatCurrency(val);
            if (col.key === 'interest_rate') return formatPercent(val);
            if (['start_date', 'maturity_date', 'next_payment_date', 'last_payment_date'].includes(col.key)) return formatDate(val);
            if (col.key === 'status') return `<span class="badge badge-${val?.toLowerCase()?.replace('_', '-')}">${formatStatus(val)}</span>`;
            return String(val ?? '');
        },
    });
}

export function destroyReportView() {
    if (unsubscribe) { unsubscribe(); unsubscribe = null; }
}
