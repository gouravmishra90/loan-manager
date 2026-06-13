/**
 * Borrower Selector Component.
 * Two-tab interface for selecting existing borrower or creating new one.
 * 
 * Tab A (Existing Borrower): Searchable dropdown with auto-populate
 * Tab B (New Borrower): Form for new borrower details
 */
import { searchBorrowers, getLatestRate } from '../api_client/borrowers.js';

/**
 * Create the borrower selector DOM element.
 * @param {object} options - Configuration
 * @param {Function} options.onBorrowerSelected - Called when a borrower is selected/entered
 * @param {object|null} options.existingLoan - Existing loan data (for edit mode)
 * @returns {HTMLElement} The selector element
 */
export function createBorrowerSelector(options = {}) {
    const { onBorrowerSelected, existingLoan } = options;

    const container = document.createElement('div');
    container.className = 'borrower-selector';
    container.innerHTML = `
        <div class="borrower-selector__tabs">
            <button type="button" class="borrower-selector__tab borrower-selector__tab--active" data-tab="existing">
                Existing Borrower
            </button>
            <button type="button" class="borrower-selector__tab" data-tab="new">
                New Borrower
            </button>
        </div>
        <div class="borrower-selector__panels">
            <div class="borrower-selector__panel borrower-selector__panel--active" data-panel="existing">
                <div class="form-group">
                    <label class="form-label" for="borrower-search">Search Borrower</label>
                    <input type="text" id="borrower-search" placeholder="Type borrower name to search..." autocomplete="off">
                    <div id="borrower-dropdown" class="borrower-selector__dropdown" style="display:none;"></div>
                </div>
                <div id="existing-borrower-fields" style="display:none;">
                    <input type="hidden" id="selected-borrower-id" value="">
                    <div class="form-group">
                        <label class="form-label" for="existing-borrower-name">Borrower Name *</label>
                        <input type="text" id="existing-borrower-name" name="borrower_name" placeholder="Borrower name">
                    </div>
                    <div class="form-group">
                        <label class="form-label" for="existing-borrower-email">Email</label>
                        <input type="email" id="existing-borrower-email" name="borrower_email" placeholder="borrower@example.com">
                    </div>
                    <div class="form-group">
                        <label class="form-label" for="existing-borrower-phone">Phone</label>
                        <input type="text" id="existing-borrower-phone" name="borrower_phone" placeholder="+91-9876543210">
                    </div>
                    <div class="form-group">
                        <label class="form-label" for="existing-borrower-rate">Interest Rate (%)</label>
                        <input type="number" id="existing-borrower-rate" step="0.01" min="0" placeholder="6.5" readonly>
                    </div>
                    <p class="borrower-selector__hint">You can modify any field. Changes will update the borrower record.</p>
                </div>
            </div>
            <div class="borrower-selector__panel" data-panel="new">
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

    // ── Tab switching ─────────────────────────────────────────────────────
    const tabs = container.querySelectorAll('.borrower-selector__tab');
    const panels = container.querySelectorAll('.borrower-selector__panel');

    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            const targetTab = tab.dataset.tab;
            tabs.forEach(t => t.classList.remove('borrower-selector__tab--active'));
            panels.forEach(p => p.classList.remove('borrower-selector__panel--active'));
            tab.classList.add('borrower-selector__tab--active');
            container.querySelector(`[data-panel="${targetTab}"]`).classList.add('borrower-selector__panel--active');
        });
    });

    // ── Search functionality (Tab A) ──────────────────────────────────────
    const searchInput = container.querySelector('#borrower-search');
    const dropdown = container.querySelector('#borrower-dropdown');
    const existingFields = container.querySelector('#existing-borrower-fields');
    let searchTimeout = null;

    searchInput.addEventListener('input', () => {
        clearTimeout(searchTimeout);
        const query = searchInput.value.trim();

        if (query.length < 2) {
            dropdown.style.display = 'none';
            return;
        }

        searchTimeout = setTimeout(async () => {
            const { data, error } = await searchBorrowers(query);
            if (data && data.length > 0) {
                dropdown.innerHTML = data.map(b => `
                    <div class="borrower-selector__option" data-id="${b.borrower_id}">
                        <strong>${b.borrower_name}</strong>
                        ${b.email ? `<span class="borrower-selector__option-email">${b.email}</span>` : ''}
                    </div>
                `).join('');
                dropdown.style.display = 'block';

                // Attach click handlers
                dropdown.querySelectorAll('.borrower-selector__option').forEach(opt => {
                    opt.addEventListener('click', () => {
                        const selected = data.find(b => b.borrower_id === parseInt(opt.dataset.id));
                        if (selected) {
                            populateExistingBorrower(selected);
                        }
                        dropdown.style.display = 'none';
                    });
                });
            } else {
                dropdown.innerHTML = '<div class="borrower-selector__no-results">No borrowers found</div>';
                dropdown.style.display = 'block';
            }
        }, 300);
    });

    // Close dropdown on outside click
    document.addEventListener('click', (e) => {
        if (!container.contains(e.target)) {
            dropdown.style.display = 'none';
        }
    });

    async function populateExistingBorrower(borrower) {
        container.querySelector('#selected-borrower-id').value = borrower.borrower_id;
        container.querySelector('#existing-borrower-name').value = borrower.borrower_name || '';
        container.querySelector('#existing-borrower-email').value = borrower.email || '';
        container.querySelector('#existing-borrower-phone').value = borrower.phone || '';
        container.querySelector('#existing-borrower-rate').value = '';
        searchInput.value = borrower.borrower_name;
        existingFields.style.display = 'block';

        // Fetch latest rate and auto-populate interest rate fields
        await fetchAndPopulateLatestRate(borrower.borrower_id);

        if (onBorrowerSelected) {
            onBorrowerSelected({
                borrower_id: borrower.borrower_id,
                borrower_name: borrower.borrower_name,
                borrower_email: borrower.email,
                borrower_phone: borrower.phone,
            });
        }
    }

    /**
     * Fetch the borrower's latest interest rate and auto-populate the form fields.
     * Fields remain editable after auto-population.
     * If no prior loans exist (empty response), fields are left blank for manual entry.
     * @param {number} borrowerId - The borrower's ID
     */
    async function fetchAndPopulateLatestRate(borrowerId) {
        try {
            const { data, error } = await getLatestRate(borrowerId);

            if (error || !data) {
                // No prior loans or API error — leave fields blank for manual entry
                return;
            }

            // Auto-populate interest rate field if data is available
            if (data.interest_rate != null) {
                const rateField = document.querySelector('#interest_rate');
                if (rateField) {
                    rateField.value = data.interest_rate;
                    rateField.removeAttribute('readonly');
                }

                // Also update the existing borrower rate display
                const existingRateField = container.querySelector('#existing-borrower-rate');
                if (existingRateField) {
                    existingRateField.value = data.interest_rate;
                    existingRateField.removeAttribute('readonly');
                }
            }

            // Auto-populate interest rate frequency field if data is available
            if (data.interest_rate_frequency) {
                const freqField = document.querySelector('#interest_rate_frequency');
                if (freqField) {
                    freqField.value = data.interest_rate_frequency;
                    freqField.removeAttribute('disabled');
                }
            }
        } catch (err) {
            // Network error or unexpected failure — leave fields blank for manual entry
            console.warn('Failed to fetch latest rate for borrower:', err);
        }
    }

    return container;
}

/**
 * Get the borrower data from the selector component.
 * @param {HTMLElement} selectorEl - The borrower selector element
 * @returns {object} - { borrower_id (if existing), borrower_name, borrower_email, borrower_phone, borrower_address }
 */
export function getBorrowerData(selectorEl) {
    const activePanel = selectorEl.querySelector('.borrower-selector__panel--active');
    const isExisting = activePanel.dataset.panel === 'existing';

    if (isExisting) {
        const borrowerId = selectorEl.querySelector('#selected-borrower-id').value;
        return {
            borrower_id: borrowerId ? parseInt(borrowerId) : null,
            borrower_name: selectorEl.querySelector('#existing-borrower-name').value.trim(),
            borrower_email: selectorEl.querySelector('#existing-borrower-email').value.trim() || null,
            borrower_phone: selectorEl.querySelector('#existing-borrower-phone').value.trim() || null,
            borrower_address: null,
        };
    } else {
        return {
            borrower_id: null,
            borrower_name: selectorEl.querySelector('#new-borrower-name').value.trim(),
            borrower_email: selectorEl.querySelector('#new-borrower-email').value.trim() || null,
            borrower_phone: selectorEl.querySelector('#new-borrower-phone').value.trim() || null,
            borrower_address: selectorEl.querySelector('#new-borrower-address').value.trim() || null,
        };
    }
}
