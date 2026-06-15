/**
 * Loan create/edit form component.
 * Opens in a modal for both create and edit modes.
 * 
 * Create mode: Includes borrower selector (existing/new) and interest rate frequency.
 * Edit mode: Allows editing loan fields (with restrictions based on status).
 */
import { createLoan, editLoan } from '../api_client/loans.js';
import { openModal, closeModal } from './shared/modal.js';
import { validateRequired, validatePrincipal, validateInterestRate, validateDate, validateInterestRateFrequency } from '../utils/validators.js';
import { displayFieldErrors, clearFieldErrors, displaySuccess, displayGlobalError } from '../utils/error_handler.js';
import { createBorrowerSelector, getBorrowerData } from './borrower_selector.js';
import { getUser } from '../state_management/auth_state.js';

/**
 * Open the Create New Loan modal.
 * Includes borrower selector (two tabs) and interest rate frequency.
 * @param {Function} onSuccess - Called after successful creation
 */
export function openCreateLoanModal(onSuccess) {
    const formEl = buildCreateForm();
    openModal(formEl, { title: 'Create New Loan', onClose: null });
    attachCreateFormHandler(formEl, onSuccess);
}

/**
 * Open the Edit Loan modal.
 * @param {object} loan - Existing loan data to pre-populate
 * @param {Function} onSuccess - Called after successful edit
 */
export function openEditLoanModal(loan, onSuccess) {
    const formEl = buildEditForm(loan);
    openModal(formEl, { title: `Edit Loan #${loan.loan_id}`, onClose: null });
    attachEditFormHandler(formEl, loan, onSuccess);
}

function buildCreateForm() {
    const form = document.createElement('form');
    form.id = 'loan-form';

    // Create borrower selector
    const borrowerSelector = createBorrowerSelector({
        onBorrowerSelected: (borrower) => {
            // Auto-populate rate from previous loan if available
        },
    });

    form.innerHTML = `
        <div id="borrower-selector-container"></div>
        <hr style="margin: var(--space-4) 0; border-color: var(--color-gray-200);">
        <h3 style="font-size: var(--font-size-base); font-weight: var(--font-weight-semibold); margin-bottom: var(--space-3);">Loan Details</h3>
        <div class="form-group">
            <label class="form-label" for="principal">Principal Amount (₹) *</label>
            <input type="number" name="principal" id="principal" step="0.01" min="0.01" placeholder="1,00,000.00">
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: var(--space-3);">
            <div class="form-group">
                <label class="form-label" for="interest_rate">Interest Rate (%) *</label>
                <input type="number" name="interest_rate" id="interest_rate" step="0.01" min="0" placeholder="6.5">
            </div>
            <div class="form-group">
                <label class="form-label" for="interest_rate_frequency">Rate Frequency *</label>
                <select name="interest_rate_frequency" id="interest_rate_frequency">
                    <option value="ANNUAL">Annual (Yearly)</option>
                    <option value="MONTHLY">Monthly</option>
                </select>
            </div>
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: var(--space-3);">
            <div class="form-group">
                <label class="form-label" for="start_date">Start Date *</label>
                <input type="date" name="start_date" id="start_date">
            </div>
            <div class="form-group">
                <label class="form-label" for="end_date">End Date (Maturity) *</label>
                <input type="date" name="end_date" id="end_date">
            </div>
        </div>
        <div class="form-group">
            <label class="form-label" for="notes">Notes</label>
            <textarea name="notes" id="notes" placeholder="Optional notes"></textarea>
        </div>
        <div style="display:flex; gap:var(--space-3); justify-content:flex-end;">
            <button type="button" class="btn btn-secondary" id="cancel-btn">Cancel</button>
            <button type="submit" class="btn btn-primary">Create Loan</button>
        </div>
    `;

    // Insert borrower selector into container
    form.querySelector('#borrower-selector-container').appendChild(borrowerSelector);

    return form;
}

function buildEditForm(loan) {
    const isActive = loan.status === 'Active';
    const user = getUser();
    const canEditTerm = user && user.role === 'PORTFOLIO_MANAGER' && !isActive;

    const form = document.createElement('form');
    form.id = 'loan-form';
    form.innerHTML = `
        <div class="form-group">
            <label class="form-label" for="borrower_name">Borrower Name *</label>
            <input type="text" name="borrower_name" id="borrower_name" value="${loan?.borrower_name || ''}" ${isActive ? 'disabled' : ''} placeholder="Full name of borrower">
        </div>
        <div class="form-group">
            <label class="form-label" for="borrower_email">Email</label>
            <input type="email" name="borrower_email" id="borrower_email" value="${loan?.borrower_email || ''}" placeholder="borrower@example.com">
        </div>
        <div class="form-group">
            <label class="form-label" for="borrower_phone">Phone</label>
            <input type="text" name="borrower_phone" id="borrower_phone" value="${loan?.borrower_phone || ''}" placeholder="+91-9876543210">
        </div>
        <div class="form-group">
            <label class="form-label" for="principal">Principal Amount (₹) *</label>
            <input type="number" name="principal" id="principal" value="${loan?.principal || ''}" ${isActive ? 'disabled' : ''} step="0.01" min="0.01" placeholder="1,00,000.00">
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: var(--space-3);">
            <div class="form-group">
                <label class="form-label" for="interest_rate">Interest Rate (%) *</label>
                <input type="number" name="interest_rate" id="interest_rate" value="${loan?.interest_rate || ''}" ${isActive ? 'disabled' : ''} step="0.01" min="0" placeholder="6.5">
            </div>
            <div class="form-group">
                <label class="form-label" for="interest_rate_frequency">Rate Frequency</label>
                <select name="interest_rate_frequency" id="interest_rate_frequency" ${isActive ? 'disabled' : ''}>
                    <option value="ANNUAL" ${loan?.interest_rate_frequency === 'ANNUAL' ? 'selected' : ''}>Annual (Yearly)</option>
                    <option value="MONTHLY" ${loan?.interest_rate_frequency === 'MONTHLY' ? 'selected' : ''}>Monthly</option>
                </select>
            </div>
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: var(--space-3);">
            <div class="form-group">
                <label class="form-label" for="start_date">Start Date *</label>
                <input type="date" name="start_date" id="start_date" value="${loan?.start_date || ''}" ${isActive ? 'disabled' : ''}>
            </div>
            <div class="form-group">
                <label class="form-label" for="end_date">End Date (Maturity) *</label>
                <input type="date" name="end_date" id="end_date" value="${loan?.maturity_date || ''}" ${!canEditTerm && isActive ? 'disabled' : ''}>
                ${canEditTerm ? '<small style="color: var(--color-gray-500);">You can edit the end date as a Portfolio Manager.</small>' : ''}
            </div>
        </div>
        <div class="form-group">
            <label class="form-label" for="notes">Notes</label>
            <textarea name="notes" id="notes" placeholder="Optional notes">${loan?.notes || ''}</textarea>
        </div>
        <div style="display:flex; gap:var(--space-3); justify-content:flex-end;">
            <button type="button" class="btn btn-secondary" id="cancel-btn">Cancel</button>
            <button type="submit" class="btn btn-primary">Save Changes</button>
        </div>
    `;
    return form;
}

function attachCreateFormHandler(formEl, onSuccess) {
    formEl.querySelector('#cancel-btn').addEventListener('click', () => closeModal());

    formEl.addEventListener('submit', async (e) => {
        e.preventDefault();
        clearFieldErrors(formEl);

        // Get borrower data from selector
        const borrowerSelectorEl = formEl.querySelector('.borrower-selector');
        const borrowerData = getBorrowerData(borrowerSelectorEl);

        // Get loan fields
        const formData = Object.fromEntries(new FormData(formEl));

        // Validation
        const errors = {};

        if (!borrowerData.borrower_name) {
            errors.borrower_name = 'Borrower name is required';
        }

        const principalCheck = validatePrincipal(formData.principal);
        if (!principalCheck.valid) errors.principal = principalCheck.message;

        const rateCheck = validateInterestRate(formData.interest_rate);
        if (!rateCheck.valid) errors.interest_rate = rateCheck.message;

        const freqCheck = validateInterestRateFrequency(formData.interest_rate_frequency);
        if (!freqCheck.valid) errors.interest_rate_frequency = freqCheck.message;

        const dateCheck = validateDate(formData.start_date);
        if (!dateCheck.valid) errors.start_date = dateCheck.message;

        const endDateCheck = validateDate(formData.end_date);
        if (!endDateCheck.valid) errors.end_date = endDateCheck.message;

        // Validate end_date > start_date
        if (!errors.start_date && !errors.end_date) {
            if (formData.end_date <= formData.start_date) {
                errors.end_date = 'End date must be after start date';
            }
        }

        if (Object.keys(errors).length > 0) {
            displayFieldErrors(formEl, errors);
            return;
        }

        // Compute loan_term_months from start_date and end_date
        const startDate = new Date(formData.start_date);
        const endDate = new Date(formData.end_date);
        const termMonths = (endDate.getFullYear() - startDate.getFullYear()) * 12
            + (endDate.getMonth() - startDate.getMonth());

        // Build payload
        const payload = {
            borrower_name: borrowerData.borrower_name,
            principal: parseFloat(formData.principal),
            interest_rate: parseFloat(formData.interest_rate),
            interest_rate_frequency: formData.interest_rate_frequency,
            loan_term_months: Math.max(termMonths, 1),
            start_date: formData.start_date,
            end_date: formData.end_date,
        };

        // Add optional borrower fields
        if (borrowerData.borrower_id) {
            payload.borrower_id = borrowerData.borrower_id;
        }
        if (borrowerData.borrower_email) {
            payload.borrower_email = borrowerData.borrower_email;
        }
        if (borrowerData.borrower_phone) {
            payload.borrower_phone = borrowerData.borrower_phone;
        }
        if (borrowerData.borrower_address) {
            payload.borrower_address = borrowerData.borrower_address;
        }
        if (formData.notes && formData.notes.trim()) {
            payload.notes = formData.notes.trim();
        }

        const result = await createLoan(payload);

        if (result.error) {
            const errMsg = result.error.message || result.error.detail?.message || 'Failed to create loan';
            displayGlobalError(errMsg);
            if (result.error.fields || result.error.detail?.fields) {
                displayFieldErrors(formEl, result.error.fields || result.error.detail.fields);
            }
            return;
        }

        closeModal();
        displaySuccess('Loan created successfully');
        if (onSuccess) onSuccess();
    });
}

function attachEditFormHandler(formEl, existingLoan, onSuccess) {
    formEl.querySelector('#cancel-btn').addEventListener('click', () => closeModal());

    formEl.addEventListener('submit', async (e) => {
        e.preventDefault();
        clearFieldErrors(formEl);

        const isActive = existingLoan.status === 'Active';
        const data = Object.fromEntries(new FormData(formEl));

        // Validation (only for non-disabled fields)
        const errors = {};
        if (!isActive) {
            const nameCheck = validateRequired(data.borrower_name, 'Borrower name');
            if (!nameCheck.valid) errors.borrower_name = nameCheck.message;
            const principalCheck = validatePrincipal(data.principal);
            if (!principalCheck.valid) errors.principal = principalCheck.message;
            const rateCheck = validateInterestRate(data.interest_rate);
            if (!rateCheck.valid) errors.interest_rate = rateCheck.message;
            const dateCheck = validateDate(data.start_date);
            if (!dateCheck.valid) errors.start_date = dateCheck.message;
            const endDateCheck = validateDate(data.end_date);
            if (!endDateCheck.valid) errors.end_date = endDateCheck.message;
            if (!errors.start_date && !errors.end_date && data.end_date <= data.start_date) {
                errors.end_date = 'End date must be after start date';
            }
        }

        if (Object.keys(errors).length > 0) {
            displayFieldErrors(formEl, errors);
            return;
        }

        // Build payload (only non-empty values for edit)
        const payload = {};
        for (const [key, val] of Object.entries(data)) {
            if (val !== '' && val !== undefined && key !== 'end_date') {
                if (key === 'principal' || key === 'interest_rate') payload[key] = parseFloat(val);
                else payload[key] = val;
            }
        }

        // Compute loan_term_months from start_date and end_date if both present
        if (data.start_date && data.end_date) {
            const s = new Date(data.start_date);
            const e = new Date(data.end_date);
            const months = (e.getFullYear() - s.getFullYear()) * 12 + (e.getMonth() - s.getMonth());
            payload.loan_term_months = Math.max(months, 1);
        }

        const result = await editLoan(existingLoan.loan_id, payload);

        if (result.error) {
            const errMsg = result.error.message || result.error.detail?.message || 'Operation failed';
            displayGlobalError(errMsg);
            if (result.error.fields || result.error.detail?.fields) {
                displayFieldErrors(formEl, result.error.fields || result.error.detail.fields);
            }
            return;
        }

        closeModal();
        displaySuccess('Loan updated successfully');
        if (onSuccess) onSuccess();
    });
}
