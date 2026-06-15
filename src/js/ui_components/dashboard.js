/**
 * Dashboard page component.
 * Shows borrower portfolio cards with Future Value,
 * plus loan list with filter/sort/pagination.
 * 
 * The dashboard is now borrower-portfolio-centric:
 * - Top section: Portfolio summary stats
 * - Main section: Borrower portfolio table (ID, Name, Contact, Principal, Active Loans, Rate, Dates, FV)
 * - Admin users see "New User" button
 */
import { listBorrowers, deleteBorrower } from '../api_client/borrowers.js';
import { getPortfolioStats } from '../api_client/reports.js';
import { getBorrowerState, setBorrowers, setSearchQuery, setBorrowerLoading, subscribeBorrower } from '../state_management/borrower_state.js';
import { getUser } from '../state_management/auth_state.js';
import { navigate } from '../router.js';
import { renderTable } from './shared/table.js';
import { renderPagination } from './shared/pagination.js';
import { openModal, closeModal } from './shared/modal.js';
import { formatCurrency, formatDate, formatPercent, formatFutureValue, formatRateFrequency } from '../utils/formatters.js';

const PORTFOLIO_COLUMNS = [
    { key: 'borrower_id', label: 'Portfolio ID' },
    { key: 'borrower_name', label: 'Borrower Name' },
    { key: 'total_principal', label: 'Total Principal' },
    { key: 'active_loan_count', label: 'Active Loans' },
    { key: 'current_rate', label: 'Interest Rate' },
    { key: 'loan_start_date', label: 'Start Date' },
    { key: 'loan_end_date', label: 'End Date' },
    { key: 'future_value', label: 'Future Value (FV)' },
];

let unsubscribe = null;

export function renderDashboard(containerEl) {
    const user = getUser();
    const isAdmin = user && user.role === 'ADMIN';

    containerEl.innerHTML = `
        <header class="app-header">
            <span class="app-header__title">Loan Management System</span>
            <nav class="app-header__nav">
                <a href="#/" class="app-header__nav-link app-header__nav-link--active">Dashboard</a>
                <a href="#/reports" class="app-header__nav-link">Reports</a>
                ${isAdmin ? '<button id="new-user-btn" class="btn btn-secondary btn-sm">New User</button>' : ''}
                <button id="logout-btn" class="btn btn-secondary btn-sm">Logout</button>
            </nav>
        </header>
        <div class="app-layout">
            <main class="app-main">
                <div class="container">
                    <div class="page-header">
                        <h1 class="page-header__title">Borrower Portfolios</h1>
                        <div class="page-header__actions">
                            <button id="create-loan-btn" class="btn btn-primary">Add New Borrower</button>
                        </div>
                    </div>
                    <div id="stats-cards" class="grid grid-4" style="margin-bottom: var(--space-8);"></div>
                    <div class="card">
                        <div class="card-header" style="display:flex; align-items:center; gap: var(--space-4);">
                            <label class="form-label" style="margin:0;">Search:</label>
                            <input type="text" id="borrower-search-filter" placeholder="Search by borrower name..." style="width: 250px;">
                        </div>
                        <div class="card-body">
                            <div id="portfolio-table"></div>
                            <div id="portfolio-pagination"></div>
                        </div>
                    </div>
                </div>
            </main>
        </div>
    `;

    // Search filter
    const searchInput = containerEl.querySelector('#borrower-search-filter');
    let searchTimeout = null;
    searchInput.addEventListener('input', () => {
        clearTimeout(searchTimeout);
        searchTimeout = setTimeout(() => {
            setSearchQuery(searchInput.value.trim());
            fetchPortfolios();
        }, 400);
    });

    // Create loan button
    containerEl.querySelector('#create-loan-btn').addEventListener('click', () => {
        import('./loan_form.js').then(m => m.openCreateLoanModal(() => fetchPortfolios()));
    });

    // Admin: New User button
    if (isAdmin) {
        containerEl.querySelector('#new-user-btn').addEventListener('click', () => {
            import('./admin_user_onboarding.js').then(m => m.openUserOnboardingModal());
        });
    }

    // Logout button
    containerEl.querySelector('#logout-btn').addEventListener('click', async () => {
        const { logout } = await import('../api_client/auth.js');
        const { clearAuth } = await import('../state_management/auth_state.js');
        await logout();
        clearAuth();
        navigate('/login');
    });

    // Subscribe to state and render
    unsubscribe = subscribeBorrower(() => renderPortfolioList(containerEl));

    // Initial fetch
    fetchStats(containerEl);
    fetchPortfolios();
}

async function fetchStats(containerEl) {
    const { data } = await getPortfolioStats();
    if (!data) return;
    const statsEl = containerEl.querySelector('#stats-cards');
    if (!statsEl) return;
    statsEl.innerHTML = `
        <div class="card"><div class="card-body">
            <div style="font-size:var(--font-size-sm);color:var(--color-gray-500);">Total Investment</div>
            <div style="font-size:var(--font-size-2xl);font-weight:var(--font-weight-bold);color:#0066cc;">${formatCurrency(data.total_investment)}</div>
        </div></div>
        <div class="card"><div class="card-body">
            <div style="font-size:var(--font-size-sm);color:var(--color-gray-500);">Portfolio Value</div>
            <div style="font-size:var(--font-size-2xl);font-weight:var(--font-weight-bold);color:#28a745;">${formatCurrency(data.total_portfolio_value)}</div>
        </div></div>
        <div class="card"><div class="card-body">
            <div style="font-size:var(--font-size-sm);color:var(--color-gray-500);">Active Loans</div>
            <div style="font-size:var(--font-size-2xl);font-weight:var(--font-weight-bold);color:#28a745;">${data.active_loan_count}</div>
        </div></div>
        <div class="card"><div class="card-body">
            <div style="font-size:var(--font-size-sm);color:var(--color-gray-500);">Delinquent</div>
            <div style="font-size:var(--font-size-2xl);font-weight:var(--font-weight-bold);color:var(--color-danger);">${data.delinquent_loan_count}</div>
        </div></div>
    `;
}

async function fetchPortfolios() {
    setBorrowerLoading(true);
    const state = getBorrowerState();
    const params = {
        page: state.pagination.page,
        pageSize: state.pagination.pageSize,
    };
    if (state.searchQuery) params.search = state.searchQuery;

    const { data, error } = await listBorrowers(params);
    if (data) {
        setBorrowers(data.items, {
            page: data.page,
            pageSize: data.page_size,
            total: data.total,
            totalPages: data.total_pages,
        });
    }
}

function renderPortfolioList(containerEl) {
    const state = getBorrowerState();
    const tableEl = containerEl.querySelector('#portfolio-table');
    const paginationEl = containerEl.querySelector('#portfolio-pagination');
    if (!tableEl || !paginationEl) return;

    const user = getUser();
    const isAdmin = user && user.role === 'ADMIN';

    // Add Actions column for ADMIN users
    const columns = isAdmin
        ? [...PORTFOLIO_COLUMNS, { key: '_actions', label: 'Actions' }]
        : PORTFOLIO_COLUMNS;

    renderTable(tableEl, columns, state.borrowers, {
        sortBy: 'borrower_id',
        sortDir: 'asc',
        onRowClick: (row) => navigate(`/borrowers/${row.borrower_id}`),
        renderCell: (col, value, row) => {
            if (col.key === '_actions') {
                return `<button class="btn btn-danger btn-sm remove-borrower-btn" data-borrower-id="${row.borrower_id}" data-borrower-name="${(row.borrower_name || '').replace(/"/g, '&quot;')}">Remove</button>`;
            }
            if (col.key === 'total_principal') return formatCurrency(value);
            if (col.key === 'future_value') return formatFutureValue(value);
            if (col.key === 'current_rate') {
                if (value === null || value === undefined) return '—';
                return formatPercent(value, row.current_rate_frequency);
            }
            if (col.key === 'loan_start_date' || col.key === 'loan_end_date') return formatDate(value);
            if (col.key === 'active_loan_count') return String(value || 0);
            return String(value ?? '—');
        },
    });

    // Attach click handlers for Remove buttons (ADMIN only)
    if (isAdmin) {
        tableEl.querySelectorAll('.remove-borrower-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                e.stopPropagation(); // Prevent row click navigation
                const borrowerId = btn.dataset.borrowerId;
                const borrowerName = btn.dataset.borrowerName;
                openRemoveBorrowerConfirmation(borrowerId, borrowerName);
            });
        });
    }

    renderPagination(paginationEl, {
        page: state.pagination.page,
        totalPages: state.pagination.totalPages,
        pageSize: state.pagination.pageSize,
    }, ({ page, pageSize }) => {
        setBorrowers(state.borrowers, { ...state.pagination, page, pageSize });
        fetchPortfolios();
    });
}

/**
 * Open a confirmation modal for removing a borrower.
 * "No" is the default focused button.
 * @param {string|number} borrowerId
 * @param {string} borrowerName
 */
function openRemoveBorrowerConfirmation(borrowerId, borrowerName) {
    const content = document.createElement('div');
    content.innerHTML = `
        <p style="margin-bottom: var(--space-4); line-height: 1.6;">
            You are about to <strong>permanently remove</strong> borrower <strong>"${borrowerName}"</strong> and all associated data including:
        </p>
        <ul style="margin-bottom: var(--space-4); padding-left: var(--space-6); line-height: 1.8;">
            <li>All loans for this borrower</li>
            <li>All portfolio events and payment records</li>
            <li>All accrual ledger and amortization entries</li>
            <li>All loan notes</li>
        </ul>
        <p style="margin-bottom: var(--space-6); color: var(--color-danger); font-weight: var(--font-weight-semibold);">
            This action cannot be undone.
        </p>
        <div style="display:flex; gap:var(--space-3); justify-content:flex-end;">
            <button type="button" class="btn btn-primary" id="confirm-no-btn">No</button>
            <button type="button" class="btn btn-danger" id="confirm-yes-btn">Yes</button>
        </div>
    `;

    openModal(content, { title: 'Confirm Borrower Removal' });

    // "No" button — close modal (default focus)
    const noBtn = content.querySelector('#confirm-no-btn');
    noBtn.addEventListener('click', () => closeModal());
    noBtn.focus();

    // "Yes" button — perform deletion
    content.querySelector('#confirm-yes-btn').addEventListener('click', async () => {
        const yesBtn = content.querySelector('#confirm-yes-btn');
        yesBtn.disabled = true;
        yesBtn.textContent = 'Removing...';

        const { error } = await deleteBorrower(borrowerId);
        if (error) {
            yesBtn.disabled = false;
            yesBtn.textContent = 'Yes';
            const errMsg = error.message || error.detail?.message || 'Failed to remove borrower';
            alert(errMsg);
            return;
        }

        closeModal();
        // Refresh the dashboard
        fetchPortfolios();
    });
}

export function destroyDashboard() {
    if (unsubscribe) { unsubscribe(); unsubscribe = null; }
}
