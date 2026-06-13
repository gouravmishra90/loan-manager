/**
 * Shared modal component.
 * CSS-driven overlay with focus trapping and Escape key to close.
 */

let activeOverlay = null;
let previousFocusEl = null;

/**
 * Open a modal dialog with the given content.
 * @param {string|HTMLElement} content - HTML string or DOM element to display in the modal
 * @param {object} options - Optional settings
 * @param {string} options.title - Modal title (shown in header)
 * @param {Function} options.onClose - Callback when modal is closed
 */
export function openModal(content, options = {}) {
    // Close any existing modal
    closeModal();

    // Remember currently focused element
    previousFocusEl = document.activeElement;

    // Create overlay
    const overlay = document.createElement('div');
    overlay.className = 'modal-overlay';
    overlay.setAttribute('role', 'dialog');
    overlay.setAttribute('aria-modal', 'true');

    // Create modal content container
    const modalContent = document.createElement('div');
    modalContent.className = 'modal-content';

    // Header with title and close button
    if (options.title) {
        const header = document.createElement('div');
        header.className = 'modal-header';

        const title = document.createElement('h3');
        title.textContent = options.title;
        header.appendChild(title);

        const closeBtn = document.createElement('button');
        closeBtn.className = 'modal-close';
        closeBtn.innerHTML = '&times;';
        closeBtn.setAttribute('aria-label', 'Close modal');
        closeBtn.addEventListener('click', () => closeModal());
        header.appendChild(closeBtn);

        modalContent.appendChild(header);
    }

    // Body
    const body = document.createElement('div');
    body.className = 'modal-body';
    if (typeof content === 'string') {
        body.innerHTML = content;
    } else if (content instanceof HTMLElement) {
        body.appendChild(content);
    }
    modalContent.appendChild(body);

    overlay.appendChild(modalContent);

    // Close on overlay click (outside modal content)
    overlay.addEventListener('click', (e) => {
        if (e.target === overlay) {
            closeModal();
        }
    });

    // Close on Escape key
    overlay.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            e.preventDefault();
            closeModal();
        }
        // Trap focus within modal
        if (e.key === 'Tab') {
            trapFocus(e, modalContent);
        }
    });

    // Store reference and options
    activeOverlay = overlay;
    activeOverlay._onClose = options.onClose || null;

    // Add to DOM
    document.body.appendChild(overlay);

    // Focus the modal content (or first focusable element)
    const firstFocusable = modalContent.querySelector(
        'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
    );
    if (firstFocusable) {
        firstFocusable.focus();
    } else {
        modalContent.setAttribute('tabindex', '-1');
        modalContent.focus();
    }
}

/**
 * Close the currently active modal.
 */
export function closeModal() {
    if (activeOverlay) {
        const onClose = activeOverlay._onClose;
        activeOverlay.remove();
        activeOverlay = null;

        // Restore focus
        if (previousFocusEl && previousFocusEl.focus) {
            previousFocusEl.focus();
        }
        previousFocusEl = null;

        // Call onClose callback
        if (typeof onClose === 'function') {
            onClose();
        }
    }
}

/**
 * Check if a modal is currently open.
 * @returns {boolean}
 */
export function isModalOpen() {
    return activeOverlay !== null;
}

/**
 * Trap focus within a container element.
 * @param {KeyboardEvent} e - The keydown event
 * @param {HTMLElement} container - The container to trap focus within
 */
function trapFocus(e, container) {
    const focusableEls = container.querySelectorAll(
        'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
    );
    if (focusableEls.length === 0) return;

    const firstEl = focusableEls[0];
    const lastEl = focusableEls[focusableEls.length - 1];

    if (e.shiftKey && document.activeElement === firstEl) {
        e.preventDefault();
        lastEl.focus();
    } else if (!e.shiftKey && document.activeElement === lastEl) {
        e.preventDefault();
        firstEl.focus();
    }
}
