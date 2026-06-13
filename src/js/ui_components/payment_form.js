/**
 * Payment form modal component.
 * Records a payment against a loan.
 */
import { recordPayment } from '../api_client/payments.js';
import { openModal, closeModal } from './shared/modal.js';
import { validatePaymentAmount, validateRequired, validateDate } from '../utils/validators.js';
import { displayFieldErrors, clearFieldErrors, displaySuccess, displayGlobalError } from '../utils/error_handler.js';
import { formatCurrency } from '../utils/formatters.js';

const PAYMENT_METHODS = ['Cash', 'Check', 'Bank_Transfer', 'Credit_Card'];

/**
 * Open the Record Payment modal for a given loan.
 * @param {object} loan - The loan to record payment against
 * @param {Function} onSuccess - Called after successful payment
 */
export function openPaymentModal(loan, onSuccess) {
    const form = document.createElement('form');
    form.id = 'payment-form';
    form.innerHTML = `
        <p style="margin-bottom: var(--space-4); color: var(--color-gray-600);">
            Current Balance: <strong>${formatCurrency(loan.current_balance)}</strong>
        </p>
        <div class="form-group">
            <label class="form-label" for="amount">Payment Amount *</label>
            <input type="number" name="amount" id="amount" step="0.01" min="0.01" max="${loan.current_balance}" placeholder="0.00" required>
        </div>
        <div class="form-group">
            <label class="form-label" for="payment_date">Payment Date *</label>
            <input type="date" name="payment_date" id="payment_date" value="${new Date().toISOString().slice(0,10)}" required>
        </div>
        <div class="form-group">
            <label class="form-label" for="payment_method">Payment Method *</label>
            <select name="payment_method" id="payment_method" required>
                ${PAYMENT_METHODS.map(m => `<option value="${m}">${m.replace('_', ' ')}</option>`).join('')}
            </select>
        </div>
        <div style="display:flex; gap:var(--space-3); justify-content:flex-end;">
            <button type="button" class="btn btn-secondary" id="cancel-btn">Cancel</button>
            <button type="submit" class="btn btn-primary">Record Payment</button>
        </div>
    `;

    openModal(form, { title: `Record Payment — Loan #${loan.loan_id}` });

    form.querySelector('#cancel-btn').addEventListener('click', () => closeModal());

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        clearFieldErrors(form);

        const amount = parseFloat(form.querySelector('#amount').value);
        const paymentDate = form.querySelector('#payment_date').value;
        const paymentMethod = form.querySelector('#payment_method').value;

        // Validate
        const errors = {};
        const amountCheck = validatePaymentAmount(amount, loan.current_balance);
        if (!amountCheck.valid) errors.amount = amountCheck.message;
        const dateCheck = validateDate(paymentDate);
        if (!dateCheck.valid) errors.payment_date = dateCheck.message;
        const methodCheck = validateRequired(paymentMethod, 'Payment method');
        if (!methodCheck.valid) errors.payment_method = methodCheck.message;

        if (Object.keys(errors).length > 0) {
            displayFieldErrors(form, errors);
            return;
        }

        const submitBtn = form.querySelector('button[type="submit"]');
        submitBtn.disabled = true;
        submitBtn.textContent = 'Processing...';

        const { data, error } = await recordPayment(loan.loan_id, {
            amount,
            payment_date: paymentDate,
            payment_method: paymentMethod,
        });

        if (error) {
            submitBtn.disabled = false;
            submitBtn.textContent = 'Record Payment';
            displayGlobalError(error.message || 'Payment failed');
            return;
        }

        closeModal();
        displaySuccess(`Payment recorded! Receipt: ${data.receipt_number}`);
        if (onSuccess) onSuccess();
    });
}
