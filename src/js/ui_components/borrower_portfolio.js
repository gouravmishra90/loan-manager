/**
 * Borrower Portfolio Detail View.
 * Displays borrower information, portfolio statistics, and associated loans.
 */
import { getBorrower } from '../api_client/borrowers.js';
import { createLoan, deleteLoan } from '../api_client/loans.js';
import { apiRequest } from '../api_client/index.js';
import { navigate } from '../router.js';
import { formatCurrency, formatDate, formatPercent, formatFutureValue, formatRateFrequency, formatStatus } from '../utils/formatters.js';
import { renderTable } from './shared/table.js';
import { getUser } from '../state_management/auth_state.js';
import { openModal, closeModal } from './shared/modal.js';
import { renderMonthlyReportSection } from './monthly_report.js';
import { renderPortfolioChart } from './portfolio_chart.js';
import { validatePrincipal, validateInterestRate, validateInterestRateFrequency, validateDate, validateRequired } from '../utils/validators.js';
import { displayFieldErrors, clearFieldErrors, displaySuccess, displayGlobalError } from '../utils/error_handler.js';

const LOAN_COLUMNS = [
    { key: 'event_display_id', label: 'Event ID' },
    { key: 'start_date', label: 'Event Date' },
    { key: 'principal', label: 'Principal' },
    { key: 'loan_term_months', label: 'Term (months)' },
    { key: 'status', label: 'Status' },
    { key: 'latest_note', label: 'Notes' },
];

/**
 * Render the borrower portfolio detail page.
 * @param {HTMLElement} containerEl - The container to render into
 * @param {object} params - Route params { id: borrower_id }
 */
export async function renderBorrowerPortfolio(containerEl, params) {
    const borrowerId = params.id;
    const user = getUser();
    const isAdmin = user && user.role === 'ADMIN';

    containerEl.innerHTML = `
        <header class="app-header">
            <span class="app-header__title">Loan Management System</span>
            <nav class="app-header__nav">
                <a href="#/" class="app-header__nav-link">Dashboard</a>
                <a href="#/reports" class="app-header__nav-link">Reports</a>
                ${isAdmin ? '<button id="new-user-btn" class="btn btn-secondary btn-sm">New User</button>' : ''}
                <button id="logout-btn" class="btn btn-secondary btn-sm">Logout</button>
            </nav>
        </header>
        <div class="app-layout">
            <main class="app-main">
                <div class="container">
                    <div class="page-header">
                        <button id="back-btn" class="btn btn-secondary btn-sm">&larr; Back to Dashboard</button>
                    </div>
                    <div id="portfolio-loading" style="text-align:center; padding: var(--space-8);">Loading portfolio...</div>
                    <div id="portfolio-content" style="display:none;"></div>
                </div>
            </main>
        </div>
    `;

    // Navigation
    containerEl.querySelector('#back-btn').addEventListener('click', () => navigate('/'));

    // Logout
    containerEl.querySelector('#logout-btn').addEventListener('click', async () => {
        const { logout } = await import('../api_client/auth.js');
        const { clearAuth } = await import('../state_management/auth_state.js');
        await logout();
        clearAuth();
        navigate('/login');
    });

    // Admin: New User button
    if (isAdmin) {
        containerEl.querySelector('#new-user-btn').addEventListener('click', () => {
            import('./admin_user_onboarding.js').then(m => m.openUserOnboardingModal());
        });
    }

    // Fetch portfolio data
    const { data, error } = await getBorrower(borrowerId);

    const loadingEl = containerEl.querySelector('#portfolio-loading');
    const contentEl = containerEl.querySelector('#portfolio-content');

    if (error || !data) {
        loadingEl.innerHTML = `<p style="color: var(--color-danger);">Failed to load portfolio. ${error?.message || ''}</p>`;
        return;
    }

    loadingEl.style.display = 'none';
    contentEl.style.display = 'block';

    renderPortfolioContent(contentEl, data, borrowerId, params);
}

/**
 * Re-render the portfolio content section (stats + loans table).
 * Used after successful loan creation to refresh without full page navigation.
 * @param {HTMLElement} contentEl - The content container
 * @param {object} data - Fresh borrower portfolio data
 */
function renderPortfolioContent(contentEl, data, borrowerId, params) {
    const user = getUser();
    const canAddLoan = user && (user.role === 'PORTFOLIO_MANAGER' || user.role === 'ADMIN');
    const isAdmin = user && user.role === 'ADMIN';

    const rateDisplay = data.current_rate !== null
        ? formatPercent(data.current_rate, data.current_rate_frequency)
        : '—';

    contentEl.innerHTML = `
        <div class="card" style="margin-bottom: var(--space-6);">
            <div class="card-header" style="display:flex; align-items:center; justify-content:space-between;">
                <h2 style="margin:0;">Borrower Portfolio #${data.borrower_id}</h2>
                ${canAddLoan ? `<div style="display:flex; gap:var(--space-2);"><button id="add-loan-btn" class="btn btn-primary btn-sm">Add Loan</button><button id="record-payment-btn" class="btn btn-secondary btn-sm">Record Payment</button></div>` : ''}
            </div>
            <div class="card-body">
                <div class="grid grid-2" style="margin-bottom: var(--space-4);">
                    <div>
                        <p><strong>Borrower Name:</strong> ${data.borrower_name}</p>
                        <p><strong>Email:</strong> ${data.email || '—'}</p>
                        <p><strong>Phone:</strong> ${data.phone || '—'}</p>
                        <p><strong>Address:</strong> ${data.address || '—'}</p>
                    </div>
                    <div>
                        <p><strong>Total Principal Invested:</strong> ${formatCurrency(data.total_principal)}</p>
                        <p><strong>Active Loans:</strong> ${data.active_loan_count}</p>
                        <p><strong>Current Interest Rate:</strong> ${rateDisplay}</p>
                        <p><strong>Loan Start Date:</strong> ${formatDate(data.loan_start_date)}</p>
                        <p><strong>Loan End Date:</strong> ${formatDate(data.loan_end_date)}</p>
                    </div>
                </div>
                ${canAddLoan ? '<button id="edit-metadata-btn" class="btn btn-secondary btn-sm" style="margin-bottom: var(--space-4);">✏️ Edit Borrower Details</button>' : ''}
                <div style="background: var(--color-primary-50, #eff6ff); padding: var(--space-4); border-radius: var(--radius-md); display: flex; align-items: center;">
                    <div style="flex: 1; text-align: center;">
                        <div style="font-size: var(--font-size-sm); color: var(--color-gray-600);">Current Value</div>
                        <div style="font-size: var(--font-size-2xl); font-weight: var(--font-weight-bold); color: var(--color-primary-700, #1d4ed8);">
                            ${formatFutureValue(data.current_value)}
                        </div>
                        <div style="font-size: var(--font-size-xs); color: var(--color-gray-500);">
                            Portfolio value as of today
                        </div>
                    </div>
                    <div style="width: 1px; align-self: stretch; background: var(--color-gray-300, #d1d5db);"></div>
                    <div style="flex: 1; text-align: center;">
                        <div style="font-size: var(--font-size-sm); color: var(--color-gray-600);">Future Value (FV)</div>
                        <div style="font-size: var(--font-size-2xl); font-weight: var(--font-weight-bold); color: var(--color-primary-700, #1d4ed8);">
                            ${formatFutureValue(data.future_value)}
                        </div>
                        <div style="font-size: var(--font-size-xs); color: var(--color-gray-500);">
                            Projected value at maturity based on compound interest
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <div id="portfolio-chart-section"></div>

        <div class="card" style="margin-top: var(--space-6);">
            <div class="card-header" style="display:flex; align-items:center; justify-content:space-between; cursor:pointer;" id="loans-section-toggle">
                <h3 style="margin:0;">Associated Loans (${data.loans ? data.loans.length : 0})</h3>
                <span id="loans-toggle-icon" style="font-size: var(--font-size-lg);">▼</span>
            </div>
            <div class="card-body" id="loans-section-body">
                <div id="borrower-loans-table"></div>
            </div>
        </div>

        <div class="card" style="margin-top: var(--space-6);">
            <div class="card-header" style="display:flex; align-items:center; justify-content:space-between; cursor:pointer;" id="payments-section-toggle">
                <h3 style="margin:0;">Payment History</h3>
                <span id="payments-toggle-icon" style="font-size: var(--font-size-lg);">▼</span>
            </div>
            <div class="card-body" id="payments-section-body">
                <div id="portfolio-payments-table"><p style="text-align:center; color: var(--color-gray-500);">Loading payments...</p></div>
            </div>
        </div>
    `;

    // Render loans table (with Actions column for ADMIN)
    const loansTableEl = contentEl.querySelector('#borrower-loans-table');

    // Render portfolio growth chart (role-checked internally)
    renderPortfolioChart(
        contentEl.querySelector('#portfolio-chart-section'),
        borrowerId,
        user ? user.role : null
    );

    const tableColumns = isAdmin
        ? [...LOAN_COLUMNS, { key: '_actions', label: 'Actions' }]
        : LOAN_COLUMNS;

    if (data.loans && data.loans.length > 0) {
        renderTable(loansTableEl, tableColumns, data.loans, {
            sortBy: 'event_display_id',
            sortDir: 'asc',
            onRowClick: (row) => navigate(`/loans/${row.loan_id}`),
            renderCell: (col, value, row) => {
                if (col.key === '_actions') {
                    return `<button class="btn btn-danger btn-sm delete-loan-btn" data-loan-id="${row.loan_id}">Remove</button>`;
                }
                if (col.key === 'principal') return formatCurrency(value);
                if (col.key === 'start_date') return formatDate(value);
                if (col.key === 'status') return `<span class="badge badge-${value?.toLowerCase()?.replace('_','-')}">${formatStatus(value)}</span>`;
                if (col.key === 'latest_note') {
                    if (!value) return '<span style="color: var(--color-gray-400);">—</span>';
                    const truncated = value.length > 40 ? value.substring(0, 40) + '…' : value;
                    return `<span title="${value.replace(/"/g, '&quot;')}">${truncated}</span>`;
                }
                return String(value ?? '—');
            },
        });

        // Attach delete handlers for ADMIN users
        if (isAdmin) {
            attachDeleteHandlers(loansTableEl, data.borrower_id);
        }
    } else {
        loansTableEl.innerHTML = '<p style="text-align:center; color: var(--color-gray-500);">No loans found for this borrower.</p>';
    }

    // Render monthly report section
    renderMonthlyReportSection(contentEl, borrowerId || data.borrower_id, user ? user.role : null);

    // Fetch and render portfolio payments
    fetchAndRenderPortfolioPayments(contentEl, data.borrower_id);

    // Collapsible section toggles
    const loansToggle = contentEl.querySelector('#loans-section-toggle');
    const loansBody = contentEl.querySelector('#loans-section-body');
    const loansIcon = contentEl.querySelector('#loans-toggle-icon');
    if (loansToggle && loansBody) {
        loansToggle.addEventListener('click', () => {
            const hidden = loansBody.style.display === 'none';
            loansBody.style.display = hidden ? '' : 'none';
            loansIcon.textContent = hidden ? '▼' : '▶';
        });
    }

    const paymentsToggle = contentEl.querySelector('#payments-section-toggle');
    const paymentsBody = contentEl.querySelector('#payments-section-body');
    const paymentsIcon = contentEl.querySelector('#payments-toggle-icon');
    if (paymentsToggle && paymentsBody) {
        paymentsToggle.addEventListener('click', () => {
            const hidden = paymentsBody.style.display === 'none';
            paymentsBody.style.display = hidden ? '' : 'none';
            paymentsIcon.textContent = hidden ? '▼' : '▶';
        });
    }

    // Add Loan button handler
    if (canAddLoan) {
        const addLoanBtn = contentEl.querySelector('#add-loan-btn');
        if (addLoanBtn) {
            addLoanBtn.addEventListener('click', () => {
                openAddLoanModal(data, async () => {
                    const { data: refreshedData } = await getBorrower(data.borrower_id);
                    if (refreshedData) {
                        renderPortfolioContent(contentEl, refreshedData, borrowerId, params);
                    }
                });
            });
        }

        // Edit Metadata button handler
        const editMetaBtn = contentEl.querySelector('#edit-metadata-btn');
        if (editMetaBtn) {
            editMetaBtn.addEventListener('click', () => {
                openEditMetadataModal(data, async () => {
                    const { data: refreshedData } = await getBorrower(data.borrower_id);
                    if (refreshedData) {
                        renderPortfolioContent(contentEl, refreshedData, borrowerId, params);
                    }
                });
            });
        }

        // Record Payment button handler
        const paymentBtn = contentEl.querySelector('#record-payment-btn');
        if (paymentBtn) {
            paymentBtn.addEventListener('click', () => {
                openRecordPaymentForBorrower(data, async () => {
                    const { data: refreshedData } = await getBorrower(data.borrower_id);
                    if (refreshedData) {
                        renderPortfolioContent(contentEl, refreshedData, borrowerId, params);
                    }
                });
            });
        }
    }
}

/**
 * Open the Add Loan modal from the Borrower Portfolio page.
 * Pre-fills borrower info (locked/non-editable) and fetches latest rate.
 * @param {object} borrowerData - The borrower portfolio data
 * @param {Function} onSuccess - Called after successful loan creation
 */
async function openAddLoanModal(borrowerData, onSuccess) {
    const form = document.createElement('form');
    form.id = 'add-loan-form';
    form.innerHTML = `
        <h4 style="font-size: var(--font-size-sm); font-weight: var(--font-weight-semibold); margin-bottom: var(--space-3);">Loan Details</h4>
        <div class="form-group">
            <label class="form-label" for="principal">Principal Amount (₹) *</label>
            <input type="number" name="principal" id="principal" step="0.01" min="0.01" placeholder="1,00,000.00">
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: var(--space-3);">
            <div class="form-group">
                <label class="form-label" for="interest_rate">Interest Rate (%) *</label>
                <input type="number" name="interest_rate" id="interest_rate" step="0.01" min="0" value="${borrowerData.current_rate != null ? borrowerData.current_rate : ''}" placeholder="6.5">
            </div>
            <div class="form-group">
                <label class="form-label" for="interest_rate_frequency">Rate Frequency *</label>
                <select name="interest_rate_frequency" id="interest_rate_frequency">
                    <option value="ANNUAL" ${(borrowerData.current_rate_frequency || '') !== 'MONTHLY' ? 'selected' : ''}>Annual (Yearly)</option>
                    <option value="MONTHLY" ${borrowerData.current_rate_frequency === 'MONTHLY' ? 'selected' : ''}>Monthly</option>
                </select>
            </div>
        </div>
        <div class="form-group">
            <label class="form-label" for="start_date">Loan Date *</label>
            <input type="date" name="start_date" id="start_date">
        </div>
        <div class="form-group">
            <label class="form-label" for="notes">Notes</label>
            <textarea name="notes" id="notes" placeholder="Optional notes"></textarea>
        </div>
        <div id="add-loan-error" style="display:none; color: var(--color-danger); margin-bottom: var(--space-3);"></div>
        <div style="display:flex; gap:var(--space-3); justify-content:flex-end;">
            <button type="button" class="btn btn-secondary" id="add-loan-cancel-btn">Cancel</button>
            <button type="submit" class="btn btn-primary" id="add-loan-submit-btn">Create Loan</button>
        </div>
    `;

    openModal(form, { title: 'Add Loan', onClose: null });

    // Cancel button
    form.querySelector('#add-loan-cancel-btn').addEventListener('click', () => closeModal());

    // Form submission
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        clearFieldErrors(form);
        const errorEl = form.querySelector('#add-loan-error');
        errorEl.style.display = 'none';

        const formData = Object.fromEntries(new FormData(form));

        // Validation
        const errors = {};
        const principalCheck = validatePrincipal(formData.principal);
        if (!principalCheck.valid) errors.principal = principalCheck.message;

        const rateCheck = validateInterestRate(formData.interest_rate);
        if (!rateCheck.valid) errors.interest_rate = rateCheck.message;

        const freqCheck = validateInterestRateFrequency(formData.interest_rate_frequency);
        if (!freqCheck.valid) errors.interest_rate_frequency = freqCheck.message;

        const dateCheck = validateDate(formData.start_date);
        if (!dateCheck.valid) errors.start_date = dateCheck.message;

        if (Object.keys(errors).length > 0) {
            displayFieldErrors(form, errors);
            return;
        }

        // Build payload — use user-entered interest rate and frequency
        const payload = {
            borrower_id: borrowerData.borrower_id,
            borrower_name: borrowerData.borrower_name,
            principal: parseFloat(formData.principal),
            interest_rate: parseFloat(formData.interest_rate),
            interest_rate_frequency: formData.interest_rate_frequency,
            loan_term_months: 12,
            start_date: formData.start_date,
        };

        // Add optional borrower fields
        if (borrowerData.email) {
            payload.borrower_email = borrowerData.email;
        }
        if (borrowerData.phone) {
            payload.borrower_phone = borrowerData.phone;
        }
        if (borrowerData.address) {
            payload.borrower_address = borrowerData.address;
        }
        if (formData.notes && formData.notes.trim()) {
            payload.notes = formData.notes.trim();
        }

        // Disable submit button to prevent double-click
        const submitBtn = form.querySelector('#add-loan-submit-btn');
        submitBtn.disabled = true;
        submitBtn.textContent = 'Creating...';

        const result = await createLoan(payload);

        if (result.error) {
            // On failure: keep modal open, display error, preserve data
            submitBtn.disabled = false;
            submitBtn.textContent = 'Create Loan';

            const errMsg = result.error.message || result.error.detail?.message || 'Failed to create loan';
            errorEl.textContent = errMsg;
            errorEl.style.display = 'block';

            if (result.error.fields || result.error.detail?.fields) {
                displayFieldErrors(form, result.error.fields || result.error.detail.fields);
            }
            return;
        }

        // On success: close modal, show success toast, refresh portfolio
        closeModal();
        displaySuccess('Loan created successfully');
        if (onSuccess) onSuccess();
    });
}

/**
 * Open the Edit Metadata modal for borrower details.
 * Allows editing: borrower_name, email, phone, address, interest_rate, start_date, end_date.
 * @param {object} borrowerData - Current borrower data
 * @param {Function} onSuccess - Called after successful update
 */
async function openEditMetadataModal(borrowerData, onSuccess) {
    const form = document.createElement('form');
    form.id = 'edit-metadata-form';
    form.innerHTML = `
        <h4 style="font-size: var(--font-size-sm); font-weight: var(--font-weight-semibold); margin-bottom: var(--space-3);">Borrower Information</h4>
        <div class="form-group">
            <label class="form-label" for="borrower_name">Borrower Name</label>
            <input type="text" name="borrower_name" id="borrower_name" value="${borrowerData.borrower_name || ''}" placeholder="Full name">
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: var(--space-3);">
            <div class="form-group">
                <label class="form-label" for="email">Email</label>
                <input type="email" name="email" id="email" value="${borrowerData.email || ''}" placeholder="borrower@example.com">
            </div>
            <div class="form-group">
                <label class="form-label" for="phone">Phone</label>
                <input type="text" name="phone" id="phone" value="${borrowerData.phone || ''}" placeholder="+91-9876543210">
            </div>
        </div>
        <div class="form-group">
            <label class="form-label" for="address">Address</label>
            <input type="text" name="address" id="address" value="${borrowerData.address || ''}" placeholder="Full address">
        </div>
        <hr style="margin: var(--space-4) 0; border-color: var(--color-gray-200);">
        <h4 style="font-size: var(--font-size-sm); font-weight: var(--font-weight-semibold); margin-bottom: var(--space-3);">Portfolio Settings</h4>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: var(--space-3);">
            <div class="form-group">
                <label class="form-label" for="interest_rate">Interest Rate (%)</label>
                <input type="number" name="interest_rate" id="interest_rate" step="0.01" min="0" value="${borrowerData.current_rate != null ? borrowerData.current_rate : ''}" placeholder="Interest rate">
            </div>
            <div class="form-group">
                <label class="form-label" for="interest_rate_frequency">Rate Frequency</label>
                <select name="interest_rate_frequency" id="interest_rate_frequency">
                    <option value="ANNUAL" ${(borrowerData.current_rate_frequency || '') !== 'MONTHLY' ? 'selected' : ''}>Yearly</option>
                    <option value="MONTHLY" ${borrowerData.current_rate_frequency === 'MONTHLY' ? 'selected' : ''}>Monthly</option>
                </select>
            </div>
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: var(--space-3);">
            <div class="form-group">
                <label class="form-label" for="start_date">Portfolio Start Date</label>
                <input type="date" name="start_date" id="start_date" value="${borrowerData.loan_start_date || ''}">
            </div>
            <div class="form-group">
                <label class="form-label" for="end_date">Portfolio End Date</label>
                <input type="date" name="end_date" id="end_date" value="${borrowerData.loan_end_date || ''}">
            </div>
        </div>
        <div id="edit-meta-error" style="display:none; color: var(--color-danger); margin-bottom: var(--space-3);"></div>
        <div style="display:flex; gap:var(--space-3); justify-content:flex-end;">
            <button type="button" class="btn btn-secondary" id="edit-meta-cancel-btn">Cancel</button>
            <button type="submit" class="btn btn-primary" id="edit-meta-submit-btn">Save Changes</button>
        </div>
    `;

    openModal(form, { title: 'Edit Borrower Details', onClose: null });

    form.querySelector('#edit-meta-cancel-btn').addEventListener('click', () => closeModal());

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const errorEl = form.querySelector('#edit-meta-error');
        errorEl.style.display = 'none';

        const formData = Object.fromEntries(new FormData(form));

        // Build PATCH payload — only include non-empty changed fields
        const payload = {};
        if (formData.borrower_name && formData.borrower_name !== borrowerData.borrower_name) {
            payload.borrower_name = formData.borrower_name;
        }
        if (formData.email !== (borrowerData.email || '')) {
            payload.email = formData.email || null;
        }
        if (formData.phone !== (borrowerData.phone || '')) {
            payload.phone = formData.phone || null;
        }
        if (formData.address !== (borrowerData.address || '')) {
            payload.address = formData.address || null;
        }
        if (formData.interest_rate) {
            payload.interest_rate = parseFloat(formData.interest_rate);
        }
        if (formData.interest_rate_frequency) {
            payload.interest_rate_frequency = formData.interest_rate_frequency;
        }
        if (formData.start_date) {
            payload.start_date = formData.start_date;
        }
        if (formData.end_date) {
            payload.end_date = formData.end_date;
        }

        if (Object.keys(payload).length === 0) {
            closeModal();
            return;
        }

        const submitBtn = form.querySelector('#edit-meta-submit-btn');
        submitBtn.disabled = true;
        submitBtn.textContent = 'Saving...';

        const result = await apiRequest('PATCH', `/borrowers/${borrowerData.borrower_id}/metadata`, payload);

        if (result.error) {
            submitBtn.disabled = false;
            submitBtn.textContent = 'Save Changes';
            const errMsg = result.error.message || result.error.detail?.message || 'Failed to update';
            errorEl.textContent = errMsg;
            errorEl.style.display = 'block';
            return;
        }

        closeModal();
        displaySuccess('Borrower details updated successfully');
        if (onSuccess) onSuccess();
    });
}

/**
 * Fetch and render portfolio-level payments in the payments table.
 */
async function fetchAndRenderPortfolioPayments(contentEl, borrowerId) {
    const paymentsEl = contentEl.querySelector('#portfolio-payments-table');
    if (!paymentsEl) return;

    const user = getUser();
    const isAdmin = user && user.role === 'ADMIN';

    const { data, error } = await apiRequest('GET', `/borrowers/${borrowerId}/payments`);
    const payments = data?.items || [];

    if (payments.length === 0) {
        paymentsEl.innerHTML = '<p style="text-align:center; color: var(--color-gray-500);">No payments recorded yet.</p>';
        return;
    }

    const paymentCols = [
        { key: 'payment_date', label: 'Date' },
        { key: 'amount', label: 'Amount' },
        { key: 'payment_method', label: 'Method' },
        { key: 'receipt_number', label: 'Receipt' },
        { key: 'notes', label: 'Notes' },
        ...(isAdmin ? [{ key: '_actions', label: 'Actions' }] : []),
    ];

    renderTable(paymentsEl, paymentCols, payments, {
        sortBy: 'payment_date',
        sortDir: 'desc',
        renderCell: (col, val, row) => {
            if (col.key === '_actions') {
                return `<button class="btn btn-danger btn-sm delete-payment-btn" data-payment-id="${row.payment_id}" data-borrower-id="${borrowerId}">Remove</button>`;
            }
            if (col.key === 'amount') return formatCurrency(val);
            if (col.key === 'payment_date') return formatDate(val);
            if (col.key === 'payment_method') return val ? val.replace('_', ' ') : '—';
            return String(val ?? '—');
        },
    });

    // Attach delete handlers for ADMIN
    if (isAdmin) {
        paymentsEl.querySelectorAll('.delete-payment-btn').forEach(btn => {
            btn.addEventListener('click', async (e) => {
                e.stopPropagation();
                const paymentId = btn.dataset.paymentId;
                const bid = btn.dataset.borrowerId;
                if (!confirm('Are you sure you want to delete this payment?')) return;

                btn.disabled = true;
                btn.textContent = 'Deleting...';

                const { error: delError } = await apiRequest('DELETE', `/borrowers/${bid}/payments/${paymentId}`);
                if (delError) {
                    btn.disabled = false;
                    btn.textContent = 'Delete';
                    displayGlobalError(delError.message || 'Failed to delete payment');
                    return;
                }

                displaySuccess('Payment deleted successfully');
                // Re-fetch full portfolio data and re-render to update stats (FV, CV)
                const { data: refreshedData } = await getBorrower(borrowerId);
                if (refreshedData) {
                    renderPortfolioContent(contentEl, refreshedData, borrowerId);
                }
            });
        });
    }
}

/**
 * Open the Record Payment modal at the portfolio level.
 * Payment is tied to the borrower portfolio, not an individual loan.
 * @param {object} borrowerData - The borrower portfolio data
 * @param {Function} onSuccess - Called after successful payment
 */
function openRecordPaymentForBorrower(borrowerData, onSuccess) {
    const form = document.createElement('form');
    form.id = 'borrower-payment-form';
    form.innerHTML = `
        <p style="margin-bottom: var(--space-4); color: var(--color-gray-600);">
            Recording payment against portfolio for <strong>${borrowerData.borrower_name}</strong>
        </p>
        <div class="form-group">
            <label class="form-label" for="amount">Payment Amount (₹) *</label>
            <input type="number" name="amount" id="amount" step="0.01" min="0.01" placeholder="0.00" required>
        </div>
        <div class="form-group">
            <label class="form-label" for="payment_date">Payment Date *</label>
            <input type="date" name="payment_date" id="payment_date" value="${new Date().toISOString().slice(0, 10)}" required>
        </div>
        <div class="form-group">
            <label class="form-label" for="payment_method">Payment Method *</label>
            <select name="payment_method" id="payment_method" required>
                <option value="Cash">Cash</option>
                <option value="Check">Check</option>
                <option value="Bank_Transfer">Bank Transfer</option>
                <option value="Credit_Card">Credit Card</option>
            </select>
        </div>
        <div class="form-group">
            <label class="form-label" for="payment_notes">Notes (optional)</label>
            <textarea name="payment_notes" id="payment_notes" rows="2" placeholder="Optional notes"></textarea>
        </div>
        <div id="payment-error" style="display:none; color: var(--color-danger); margin-bottom: var(--space-3);"></div>
        <div style="display:flex; gap:var(--space-3); justify-content:flex-end;">
            <button type="button" class="btn btn-secondary" id="payment-cancel-btn">Cancel</button>
            <button type="submit" class="btn btn-primary" id="payment-submit-btn">Record Payment</button>
        </div>
    `;

    openModal(form, { title: `Record Payment — ${borrowerData.borrower_name}` });

    form.querySelector('#payment-cancel-btn').addEventListener('click', () => closeModal());

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        clearFieldErrors(form);
        const errorEl = form.querySelector('#payment-error');
        errorEl.style.display = 'none';

        const amount = parseFloat(form.querySelector('#amount').value);
        const paymentDate = form.querySelector('#payment_date').value;
        const paymentMethod = form.querySelector('#payment_method').value;
        const notes = form.querySelector('#payment_notes').value.trim() || null;

        // Validate
        const errors = {};
        if (isNaN(amount) || amount <= 0) errors.amount = 'Amount must be greater than zero';
        const dateCheck = validateDate(paymentDate);
        if (!dateCheck.valid) errors.payment_date = dateCheck.message;
        const methodCheck = validateRequired(paymentMethod, 'Payment method');
        if (!methodCheck.valid) errors.payment_method = methodCheck.message;

        if (Object.keys(errors).length > 0) {
            displayFieldErrors(form, errors);
            return;
        }

        const submitBtn = form.querySelector('#payment-submit-btn');
        submitBtn.disabled = true;
        submitBtn.textContent = 'Processing...';

        const { data, error } = await apiRequest('POST', `/borrowers/${borrowerData.borrower_id}/payments`, {
            amount,
            payment_date: paymentDate,
            payment_method: paymentMethod,
            notes,
        });

        if (error) {
            submitBtn.disabled = false;
            submitBtn.textContent = 'Record Payment';
            const errMsg = error.message || error.detail?.message || 'Payment failed';
            errorEl.textContent = errMsg;
            errorEl.style.display = 'block';
            return;
        }

        closeModal();
        displaySuccess(`Payment recorded! Receipt: ${data.receipt_number}`);
        if (onSuccess) onSuccess();
    });
}

/**
 * Attach click handlers to all delete-loan buttons in the table.
 * @param {HTMLElement} tableEl - The loans table container element
 * @param {number} borrowerId - The borrower ID for refreshing after deletion
 * @param {HTMLElement} [containerEl] - Optional container for full page re-render
 * @param {object} [params] - Optional route params for full page re-render
 */
function attachDeleteHandlers(tableEl, borrowerId, containerEl, params) {
    tableEl.querySelectorAll('.delete-loan-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.stopPropagation(); // Prevent row click navigation
            const loanId = btn.dataset.loanId;
            showDeleteConfirmation(loanId, borrowerId, containerEl, params);
        });
    });
}

/**
 * Show a confirmation dialog before deleting a loan.
 * On confirm, calls DELETE /api/v1/loans/{id} and refreshes the portfolio.
 * @param {string|number} loanId - The loan ID to delete
 * @param {string|number} borrowerId - The borrower ID (for refresh)
 * @param {HTMLElement} [containerEl] - Optional container for full page re-render
 * @param {object} [params] - Optional route params for full page re-render
 */
function showDeleteConfirmation(loanId, borrowerId, containerEl, params) {
    const confirmContent = document.createElement('div');
    confirmContent.innerHTML = `
        <p style="margin-bottom: var(--space-4);">Are you sure you want to delete this loan?</p>
        <p style="font-size: var(--font-size-sm); color: var(--color-gray-600); margin-bottom: var(--space-4);">
            This action will soft-delete loan <strong>#${loanId}</strong> and recalculate the borrower's portfolio metrics.
        </p>
        <div id="delete-loan-error" style="display:none; color: var(--color-danger); margin-bottom: var(--space-3);"></div>
        <div style="display:flex; gap:var(--space-3); justify-content:flex-end;">
            <button type="button" class="btn btn-secondary" id="delete-loan-cancel-btn">Cancel</button>
            <button type="button" class="btn btn-danger" id="delete-loan-confirm-btn">Delete Loan</button>
        </div>
    `;

    openModal(confirmContent, { title: 'Confirm Loan Deletion' });

    // Cancel button
    confirmContent.querySelector('#delete-loan-cancel-btn').addEventListener('click', () => closeModal());

    // Confirm button
    confirmContent.querySelector('#delete-loan-confirm-btn').addEventListener('click', async () => {
        const confirmBtn = confirmContent.querySelector('#delete-loan-confirm-btn');
        const errorEl = confirmContent.querySelector('#delete-loan-error');
        errorEl.style.display = 'none';

        // Disable button to prevent double-click
        confirmBtn.disabled = true;
        confirmBtn.textContent = 'Deleting...';

        const { data, error } = await deleteLoan(loanId);

        if (error) {
            // Show error in the confirmation dialog
            confirmBtn.disabled = false;
            confirmBtn.textContent = 'Delete Loan';
            const errMsg = error.message || error.detail?.message || 'Failed to delete loan';
            errorEl.textContent = errMsg;
            errorEl.style.display = 'block';
            return;
        }

        // Success: close modal, show success message, refresh portfolio
        closeModal();
        displaySuccess('Loan deleted successfully');

        // Refresh portfolio data
        if (containerEl && params) {
            // Full page re-render (called from main renderBorrowerPortfolio)
            renderBorrowerPortfolio(containerEl, params);
        } else {
            // Refresh content section only (called from renderPortfolioContent)
            const contentEl = document.querySelector('#portfolio-content');
            if (contentEl) {
                const { data: refreshedData, error: refreshError } = await getBorrower(borrowerId);
                if (!refreshError && refreshedData) {
                    renderPortfolioContent(contentEl, refreshedData);
                }
            }
        }
    });
}
