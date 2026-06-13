/**
 * Column configuration panel.
 * Allows users to show/hide columns and reorder them via drag-and-drop.
 */
import { openModal, closeModal } from './shared/modal.js';
import { getReportState, setColumnConfig, resetColumnConfig, getDefaultColumns } from '../state_management/report_state.js';
import { enableDragDrop } from '../utils/drag_drop.js';

/**
 * Open the column configuration modal.
 * @param {Function} onApply - Called after user applies changes
 */
export function openColumnConfig(onApply) {
    const { columnConfig } = getReportState();
    // Clone config for editing
    let workingConfig = columnConfig.map(c => ({ ...c }));

    const container = document.createElement('div');
    container.innerHTML = `
        <p style="margin-bottom:var(--space-4); font-size:var(--font-size-sm); color:var(--color-gray-600);">
            Check/uncheck to show/hide columns. Drag to reorder.
        </p>
        <div id="column-list" style="margin-bottom:var(--space-6);"></div>
        <div style="display:flex; gap:var(--space-3); justify-content:flex-end;">
            <button id="reset-btn" class="btn btn-secondary">Reset to Default</button>
            <button id="cancel-btn" class="btn btn-secondary">Cancel</button>
            <button id="apply-btn" class="btn btn-primary">Apply</button>
        </div>
    `;

    renderColumnList(container, workingConfig);

    openModal(container, { title: 'Customize Columns' });

    // Event handlers
    container.querySelector('#apply-btn').addEventListener('click', () => {
        setColumnConfig(workingConfig);
        closeModal();
        if (onApply) onApply();
    });

    container.querySelector('#cancel-btn').addEventListener('click', () => closeModal());

    container.querySelector('#reset-btn').addEventListener('click', () => {
        workingConfig = getDefaultColumns();
        renderColumnList(container, workingConfig);
    });
}

function renderColumnList(container, config) {
    const listEl = container.querySelector('#column-list');
    listEl.innerHTML = '';
    listEl.style.cssText = 'display:flex;flex-direction:column;gap:var(--space-2);';

    config.sort((a, b) => a.order - b.order).forEach((col, idx) => {
        const item = document.createElement('div');
        item.dataset.id = col.key;
        item.style.cssText = 'display:flex;align-items:center;gap:var(--space-3);padding:var(--space-2) var(--space-3);border:1px solid var(--color-gray-200);border-radius:var(--radius-md);background:var(--color-white);';
        item.innerHTML = `
            <span style="cursor:grab;color:var(--color-gray-400);">☰</span>
            <input type="checkbox" ${col.visible ? 'checked' : ''} data-key="${col.key}" style="width:auto;">
            <span style="flex:1;">${col.label}</span>
        `;

        // Checkbox toggle
        item.querySelector('input[type="checkbox"]').addEventListener('change', (e) => {
            const target = config.find(c => c.key === col.key);
            if (target) target.visible = e.target.checked;
        });

        listEl.appendChild(item);
    });

    // Enable drag-and-drop
    enableDragDrop(listEl, (newOrder) => {
        newOrder.forEach((key, idx) => {
            const target = config.find(c => c.key === key);
            if (target) target.order = idx;
        });
    });
}
