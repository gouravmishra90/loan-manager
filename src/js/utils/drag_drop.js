/**
 * Drag-and-drop utility for reordering list items.
 * Uses the native HTML5 Drag and Drop API.
 */

/**
 * Enable drag-and-drop reordering on a list element.
 * Each direct child of listEl becomes a draggable item.
 * 
 * @param {HTMLElement} listEl - The container element whose children are draggable
 * @param {Function} onReorder - Callback called with the new order array after a successful drop.
 *                               Receives an array of data-id attribute values in the new order.
 */
export function enableDragDrop(listEl, onReorder) {
    if (!listEl) return;

    let draggedEl = null;

    // Make all children draggable
    const items = listEl.children;
    for (const item of items) {
        item.setAttribute('draggable', 'true');
        item.style.cursor = 'grab';
    }

    listEl.addEventListener('dragstart', (e) => {
        draggedEl = e.target.closest('[draggable="true"]');
        if (!draggedEl) return;

        draggedEl.classList.add('dragging');
        e.dataTransfer.effectAllowed = 'move';
        e.dataTransfer.setData('text/plain', draggedEl.dataset.id || '');
    });

    listEl.addEventListener('dragend', (e) => {
        if (draggedEl) {
            draggedEl.classList.remove('dragging');
            draggedEl = null;
        }
        // Remove all drop indicators
        listEl.querySelectorAll('.drag-over').forEach(el => el.classList.remove('drag-over'));
    });

    listEl.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.dataTransfer.dropEffect = 'move';

        const target = e.target.closest('[draggable="true"]');
        if (!target || target === draggedEl) return;

        // Remove previous indicators
        listEl.querySelectorAll('.drag-over').forEach(el => el.classList.remove('drag-over'));
        target.classList.add('drag-over');
    });

    listEl.addEventListener('dragleave', (e) => {
        const target = e.target.closest('[draggable="true"]');
        if (target) {
            target.classList.remove('drag-over');
        }
    });

    listEl.addEventListener('drop', (e) => {
        e.preventDefault();

        const target = e.target.closest('[draggable="true"]');
        if (!target || !draggedEl || target === draggedEl) return;

        // Determine insertion position
        const rect = target.getBoundingClientRect();
        const midY = rect.top + rect.height / 2;
        const insertBefore = e.clientY < midY;

        if (insertBefore) {
            listEl.insertBefore(draggedEl, target);
        } else {
            listEl.insertBefore(draggedEl, target.nextSibling);
        }

        // Remove indicators
        target.classList.remove('drag-over');

        // Compute new order and notify callback
        const newOrder = Array.from(listEl.children)
            .filter(child => child.hasAttribute('draggable'))
            .map(child => child.dataset.id);

        if (typeof onReorder === 'function') {
            onReorder(newOrder);
        }
    });
}

/**
 * Disable drag-and-drop on a list element.
 * @param {HTMLElement} listEl - The container element
 */
export function disableDragDrop(listEl) {
    if (!listEl) return;
    for (const item of listEl.children) {
        item.removeAttribute('draggable');
        item.style.cursor = '';
        item.classList.remove('dragging', 'drag-over');
    }
}
