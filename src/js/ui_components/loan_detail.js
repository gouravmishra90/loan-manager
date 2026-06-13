/**
 * Loan detail (event) view component.
 * Shows loan details, borrower info, status change, and notes.
 */
import { getLoan, changeLoanStatus } from '../api_client/loans.js';
import { apiRequest } from '../api_client/index.js';
import { navigate } from '../router.js';
import { renderTable } from './shared/table.js';
import { openModal, closeModal } from './shared/modal.js';
import { formatCurrency, formatDate, formatPercent, formatStatus } from '../utils/formatters.js';
import { displayGlobalError, displaySuccess } from '../utils/error_handler.js';

// Status transitions map (mirrors backend status_machine.py)
const VALID_TRANSITIONS = {
    'Pending': ['Approved', 'Rejected'],
    'Approved': ['Active'],
    'Active': ['Delinquent', 'Default', 'Paid_Off'],
    'Delinquent': ['Active', 'Default'],
    'Rejected': [],
    'Paid_Off': [],
    'Default': [],
};

/**
 * Render the loan detail page.
 * @param {HTMLElement} containerEl - The #app element
 * @param {object} params - Route params with { id }
 */
export async function renderLoanDetail(containerEl, params) {
    const loanId = params.id;
    containerEl.innerHTML = '<div class="app-layout"><main class="app-main"><div class="container"><p>Loading...</p></div></main></div>';

    const { data: loan, error } = await getLoan(loanId);
    if (error || !loan) {
        const backTarget = params.borrowerId ? `#/borrowers/${params.borrowerId}` : '#/';
        containerEl.innerHTML = `<div class="app-layout"><main class="app-main"><div class="container"><p>Loan not found.</p><a href="${backTarget}" class="btn btn-primary">Back</a></div></main></div>`;
        return;
    }

    const portfolioHref = loan.borrower_id ? `#/borrowers/${loan.borrower_id}` : '#/';

    // Fetch notes for this loan
    const { data: notesData } = await apiRequest('GET', `/loans/${loanId}/notes`);
    const notes = notesData?.items || [];

    const nextStatuses = VALID_TRANSITIONS[loan.status] || [];

    containerEl.innerHTML = `
        <header class="app-header">
            <span class="app-header__title">Loan Management System</span>
            <nav class="app-header__nav">
                <a href="#/" class="app-header__nav-link">Dashboard</a>
                <a href="#/reports" class="app-header__nav-link">Reports</a>
            </nav>
        </header>
        <div class="app-layout">
            <main class="app-main">
                <div class="container">
                    <div class="breadcrumbs">
                        <a href="#/">Dashboard</a>
                        <span class="breadcrumbs__separator">/</span>
                        <a href="${portfolioHref}">Borrower Portfolio</a>
                        <span class="breadcrumbs__separator">/</span>
                        <span class="breadcrumbs__current">Loan #${loan.loan_id}</span>
                    </div>
                    <div class="page-header">
                        <h1 class="page-header__title">Loan #${loan.loan_id} — ${loan.borrower_name}</h1>
                        <div class="page-header__actions">
                            <button id="add-note-btn" class="btn btn-primary">Add Note</button>
                            <a href="${portfolioHref}" class="btn btn-secondary">Back to Portfolio</a>
                        </div>
                    </div>

                    <div class="grid grid-2" style="margin-bottom: var(--space-8);">
                        <div class="card"><div class="card-body">
                            <h4>Loan Details</h4>
                            <table class="table" style="margin-top:var(--space-4);">
                                <tr><td><strong>Status</strong></td><td><span class="badge badge-${loan.status?.toLowerCase()?.replace('_','-')}">${formatStatus(loan.status)}</span></td></tr>
                                <tr><td><strong>Principal</strong></td><td>${formatCurrency(loan.principal)}</td></tr>
                                <tr><td><strong>Interest Rate</strong></td><td>${formatPercent(loan.interest_rate)}</td></tr>
                                <tr><td><strong>Term</strong></td><td>${loan.loan_term_months} months</td></tr>
                                <tr><td><strong>Current Balance</strong></td><td>${formatCurrency(loan.current_balance)}</td></tr>
                                <tr><td><strong>Start Date</strong></td><td>${formatDate(loan.start_date)}</td></tr>
                                <tr><td><strong>Maturity Date</strong></td><td>${formatDate(loan.maturity_date)}</td></tr>
                                <tr><td><strong>Next Payment</strong></td><td>${formatDate(loan.next_payment_date)}</td></tr>
                            </table>
                        </div></div>
                        <div class="card"><div class="card-body">
                            <h4>Borrower Info</h4>
                            <table class="table" style="margin-top:var(--space-4);">
                                <tr><td><strong>Name</strong></td><td>${loan.borrower_name}</td></tr>
                                <tr><td><strong>Email</strong></td><td>${loan.borrower_email || '—'}</td></tr>
                                <tr><td><strong>Phone</strong></td><td>${loan.borrower_phone || '—'}</td></tr>
                            </table>
                            ${nextStatuses.length > 0 ? `
                            <div style="margin-top:var(--space-4);">
                                <label class="form-label">Change Status:</label>
                                <select id="status-select" style="width:auto;">
                                    <option value="">— Select —</option>
                                    ${nextStatuses.map(s => `<option value="${s}">${formatStatus(s)}</option>`).join('')}
                                </select>
                            </div>` : ''}
                        </div></div>
                    </div>

                    <div class="card">
                        <div class="card-header"><h4>Notes (${notes.length})</h4></div>
                        <div class="card-body">
                            <div id="notes-section">
                                ${notes.length > 0 ? `
                                    <table class="table">
                                        <thead>
                                            <tr>
                                                <th>Date & Time</th>
                                                <th>Added By</th>
                                                <th>Notes</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            ${notes.map(n => `
                                                <tr>
                                                    <td>${formatDateTime(n.created_at)}</td>
                                                    <td>${n.added_by_name}</td>
                                                    <td>${escapeHtml(n.note_text)}</td>
                                                </tr>
                                            `).join('')}
                                        </tbody>
                                    </table>
                                ` : '<p style="text-align:center; color: var(--color-gray-500);">No notes yet.</p>'}
                            </div>
                        </div>
                    </div>
                </div>
            </main>
        </div>
    `;

    // Event handlers
    const statusSelect = containerEl.querySelector('#status-select');
    if (statusSelect) {
        statusSelect.addEventListener('change', async () => {
            const newStatus = statusSelect.value;
            if (!newStatus) return;
            const { data: updated, error: err } = await changeLoanStatus(loanId, newStatus);
            if (err) { displayGlobalError(err.message || 'Status change failed'); return; }
            displaySuccess(`Status changed to ${formatStatus(newStatus)}`);
            renderLoanDetail(containerEl, params);
        });
    }

    containerEl.querySelector('#add-note-btn').addEventListener('click', () => {
        openAddNoteModal(loanId, () => renderLoanDetail(containerEl, params));
    });
}

/**
 * Open modal to add a note to a loan.
 */
function openAddNoteModal(loanId, onSuccess) {
    const form = document.createElement('form');
    form.id = 'add-note-form';
    form.innerHTML = `
        <div class="form-group">
            <label class="form-label" for="note_text">Note *</label>
            <textarea name="note_text" id="note_text" rows="4" placeholder="Enter your note here..." required style="width:100%;"></textarea>
        </div>
        <div id="note-error" style="display:none; color: var(--color-danger); margin-bottom: var(--space-3);"></div>
        <div style="display:flex; gap:var(--space-3); justify-content:flex-end;">
            <button type="button" class="btn btn-secondary" id="note-cancel-btn">Cancel</button>
            <button type="submit" class="btn btn-primary" id="note-submit-btn">Save Note</button>
        </div>
    `;

    openModal(form, { title: `Add Note — Loan #${loanId}` });

    form.querySelector('#note-cancel-btn').addEventListener('click', () => closeModal());

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const noteText = form.querySelector('#note_text').value.trim();
        const errorEl = form.querySelector('#note-error');
        errorEl.style.display = 'none';

        if (!noteText) {
            errorEl.textContent = 'Note text is required';
            errorEl.style.display = 'block';
            return;
        }

        const submitBtn = form.querySelector('#note-submit-btn');
        submitBtn.disabled = true;
        submitBtn.textContent = 'Saving...';

        const { data, error } = await apiRequest('POST', `/loans/${loanId}/notes`, { note_text: noteText });

        if (error) {
            submitBtn.disabled = false;
            submitBtn.textContent = 'Save Note';
            errorEl.textContent = error.message || 'Failed to save note';
            errorEl.style.display = 'block';
            return;
        }

        closeModal();
        displaySuccess('Note added successfully');
        if (onSuccess) onSuccess();
    });
}

/**
 * Format a datetime string for display.
 */
function formatDateTime(dtStr) {
    if (!dtStr) return '—';
    try {
        const dt = new Date(dtStr);
        return dt.toLocaleString('en-IN', {
            day: '2-digit',
            month: 'short',
            year: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
        });
    } catch {
        return dtStr;
    }
}

/**
 * Escape HTML to prevent XSS in note text.
 */
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
