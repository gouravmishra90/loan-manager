/**
 * Shared pagination component.
 * Renders page navigation and page-size selector.
 */

/**
 * Render pagination controls.
 * @param {HTMLElement} containerEl - Container to render into
 * @param {object} state - Pagination state
 * @param {number} state.page - Current page (1-based)
 * @param {number} state.totalPages - Total number of pages
 * @param {number} state.pageSize - Current page size
 * @param {number[]} state.pageSizes - Available page sizes (default [10, 25, 50])
 * @param {Function} onChange - Callback with { page, pageSize } when user changes page or size
 */
export function renderPagination(containerEl, state, onChange) {
    if (!containerEl) return;

    const { page = 1, totalPages = 1, pageSize = 25, pageSizes = [10, 25, 50] } = state;

    const wrapper = document.createElement('div');
    wrapper.className = 'pagination';
    wrapper.style.cssText = 'display: flex; align-items: center; justify-content: space-between; padding: var(--space-4) 0; gap: var(--space-4); flex-wrap: wrap;';

    // ── Page size selector ──────────────────────────────────────
    const sizeGroup = document.createElement('div');
    sizeGroup.style.cssText = 'display: flex; align-items: center; gap: var(--space-2); font-size: var(--font-size-sm);';

    const sizeLabel = document.createElement('span');
    sizeLabel.textContent = 'Show:';
    sizeGroup.appendChild(sizeLabel);

    const sizeSelect = document.createElement('select');
    sizeSelect.style.cssText = 'width: auto; padding: var(--space-1) var(--space-2); font-size: var(--font-size-sm);';
    pageSizes.forEach(size => {
        const option = document.createElement('option');
        option.value = size;
        option.textContent = `${size} per page`;
        option.selected = size === pageSize;
        sizeSelect.appendChild(option);
    });
    sizeSelect.addEventListener('change', () => {
        onChange({ page: 1, pageSize: parseInt(sizeSelect.value, 10) });
    });
    sizeGroup.appendChild(sizeSelect);
    wrapper.appendChild(sizeGroup);

    // ── Page navigation ─────────────────────────────────────────
    const navGroup = document.createElement('div');
    navGroup.style.cssText = 'display: flex; align-items: center; gap: var(--space-1);';

    // Prev button
    const prevBtn = document.createElement('button');
    prevBtn.className = 'btn btn-secondary btn-sm';
    prevBtn.textContent = '← Prev';
    prevBtn.disabled = page <= 1;
    prevBtn.addEventListener('click', () => {
        if (page > 1) onChange({ page: page - 1, pageSize });
    });
    navGroup.appendChild(prevBtn);

    // Page info
    const pageInfo = document.createElement('span');
    pageInfo.style.cssText = 'padding: 0 var(--space-3); font-size: var(--font-size-sm); color: var(--color-gray-600);';
    pageInfo.textContent = `Page ${page} of ${totalPages || 1}`;
    navGroup.appendChild(pageInfo);

    // Next button
    const nextBtn = document.createElement('button');
    nextBtn.className = 'btn btn-secondary btn-sm';
    nextBtn.textContent = 'Next →';
    nextBtn.disabled = page >= totalPages;
    nextBtn.addEventListener('click', () => {
        if (page < totalPages) onChange({ page: page + 1, pageSize });
    });
    navGroup.appendChild(nextBtn);

    wrapper.appendChild(navGroup);

    // Replace container contents
    containerEl.innerHTML = '';
    containerEl.appendChild(wrapper);
}
