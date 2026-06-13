/**
 * Error handling utilities for the Loan Management System.
 * Parses API error envelopes and displays user-friendly messages.
 */

/**
 * Parse an API error response into a structured error object.
 * @param {object} response - API response body (already parsed JSON)
 * @returns {{ code: string, message: string, fields: object|null }}
 */
export function parseApiError(response) {
    if (response && response.error) {
        return {
            code: response.error.code || 'UNKNOWN_ERROR',
            message: response.error.message || 'An unexpected error occurred',
            fields: response.error.fields || null,
        };
    }
    // Handle cases where the error format is the detail directly (FastAPI HTTPException)
    if (response && response.detail) {
        if (typeof response.detail === 'object') {
            return {
                code: response.detail.code || 'UNKNOWN_ERROR',
                message: response.detail.message || 'An unexpected error occurred',
                fields: response.detail.fields || null,
            };
        }
        return {
            code: 'UNKNOWN_ERROR',
            message: String(response.detail),
            fields: null,
        };
    }
    return {
        code: 'UNKNOWN_ERROR',
        message: 'An unexpected error occurred',
        fields: null,
    };
}

/**
 * Display field-level error messages next to form inputs.
 * Clears any previously displayed errors first.
 * 
 * @param {HTMLFormElement} formEl - The form element containing the inputs
 * @param {object} fields - Map of field names to error messages (e.g., { principal: "Must be > 0" })
 */
export function displayFieldErrors(formEl, fields) {
    if (!formEl || !fields) return;

    // Clear existing errors
    clearFieldErrors(formEl);

    // Display new errors
    for (const [fieldName, message] of Object.entries(fields)) {
        const input = formEl.querySelector(`[name="${fieldName}"]`);
        if (!input) continue;

        // Add error class to parent form-group
        const formGroup = input.closest('.form-group');
        if (formGroup) {
            formGroup.classList.add('has-error');
        }

        // Create and insert error message element
        const errorEl = document.createElement('span');
        errorEl.className = 'form-error';
        errorEl.textContent = message;
        errorEl.setAttribute('role', 'alert');
        errorEl.setAttribute('aria-live', 'polite');

        // Insert after the input
        input.parentNode.insertBefore(errorEl, input.nextSibling);
    }
}

/**
 * Clear all field-level errors from a form.
 * @param {HTMLFormElement} formEl - The form element
 */
export function clearFieldErrors(formEl) {
    if (!formEl) return;

    // Remove error messages
    formEl.querySelectorAll('.form-error').forEach(el => el.remove());

    // Remove error classes
    formEl.querySelectorAll('.has-error').forEach(el => el.classList.remove('has-error'));
}

/**
 * Display a global error message as a toast/banner at the top of the page.
 * Auto-dismisses after 5 seconds.
 * 
 * @param {string} message - Error message to display
 * @param {string} type - Alert type: 'error', 'warning', 'success' (default: 'error')
 */
export function displayGlobalError(message, type = 'error') {
    // Remove any existing toast
    const existing = document.getElementById('global-toast');
    if (existing) existing.remove();

    const toast = document.createElement('div');
    toast.id = 'global-toast';
    toast.className = `alert alert-${type}`;
    toast.setAttribute('role', 'alert');
    toast.setAttribute('aria-live', 'assertive');
    toast.style.cssText = `
        position: fixed;
        top: 80px;
        right: 20px;
        z-index: 300;
        max-width: 400px;
        animation: slideIn 0.3s ease;
    `;
    toast.innerHTML = `
        <span>${message}</span>
        <button onclick="this.parentElement.remove()" style="background:none;border:none;cursor:pointer;font-size:1.2rem;margin-left:auto;">&times;</button>
    `;

    document.body.appendChild(toast);

    // Auto-dismiss after 5 seconds
    setTimeout(() => {
        if (toast.parentElement) {
            toast.remove();
        }
    }, 5000);
}

/**
 * Display a success message as a toast.
 * @param {string} message - Success message to display
 */
export function displaySuccess(message) {
    displayGlobalError(message, 'success');
}
