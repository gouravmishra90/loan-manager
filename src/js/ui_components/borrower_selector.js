/**
 * Borrower Selector Component.
 * Form for creating a new borrower when adding a loan.
 */

/**
 * Create the borrower selector DOM element.
 * @param {object} options - Configuration
 * @param {Function} options.onBorrowerSelected - Called when a borrower is selected/entered
 * @param {object|null} options.existingLoan - Existing loan data (for edit mode)
 * @returns {HTMLElement} The selector element
 */
export function createBorrowerSelector(options = {}) {
    const container = document.createElement('div');
    container.className = 'borrower-selector';

    container.innerHTML = `
        <div class="borrower-selector__panels">
            <div class="borrower-selector__panel borrower-selector__panel--active" data-panel="new">
                <div class="form-group">
                    <label class="form-label" for="new-borrower-name">Borrower Name *</label>
                    <input type="text" id="new-borrower-name" name="borrower_name" placeholder="Full name of borrower">
                </div>
                <div class="form-group">
                    <label class="form-label" for="new-borrower-email">Email</label>
                    <input type="email" id="new-borrower-email" name="borrower_email" placeholder="borrower@example.com">
                </div>
                <div class="form-group">
                    <label class="form-label" for="new-borrower-phone">Phone</label>
                    <input type="text" id="new-borrower-phone" name="borrower_phone" placeholder="+91-9876543210">
                </div>
                <div class="form-group">
                    <label class="form-label" for="new-borrower-address">Address</label>
                    <textarea id="new-borrower-address" name="borrower_address" placeholder="Full address"></textarea>
                </div>
            </div>
        </div>
    `;

    return container;
}

/**
 * Get the borrower data from the selector component.
 * @param {HTMLElement} selectorEl - The borrower selector element
 * @returns {object} - { borrower_id, borrower_name, borrower_email, borrower_phone, borrower_address }
 */
export function getBorrowerData(selectorEl) {
    return {
        borrower_id: null,
        borrower_name: selectorEl.querySelector('#new-borrower-name').value.trim(),
        borrower_email: selectorEl.querySelector('#new-borrower-email').value.trim() || null,
        borrower_phone: selectorEl.querySelector('#new-borrower-phone').value.trim() || null,
        borrower_address: selectorEl.querySelector('#new-borrower-address').value.trim() || null,
    };
}
