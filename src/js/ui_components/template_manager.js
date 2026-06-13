/**
 * Template manager component.
 * Allows loading, saving, editing, and deleting report templates.
 */
import { openModal, closeModal } from './shared/modal.js';
import { listTemplates, createTemplate, updateTemplate, deleteTemplate } from '../api_client/templates.js';
import { getReportState, setActiveTemplate, setTemplates, getVisibleColumns } from '../state_management/report_state.js';
import { getUser } from '../state_management/auth_state.js';
import { validateTemplateName } from '../utils/validators.js';
import { displaySuccess, displayGlobalError, displayFieldErrors, clearFieldErrors } from '../utils/error_handler.js';
import { formatDate } from '../utils/formatters.js';

/**
 * Open the template manager modal.
 * @param {'load'|'save'} mode - Open in load or save mode
 * @param {Function} onApply - Called after a template is loaded or saved
 */
export async function openTemplateManager(mode, onApply) {
    if (mode === 'save') {
        openSaveTemplateModal(onApply);
        return;
    }
    // Load mode
    openLoadTemplateModal(onApply);
}

async function openLoadTemplateModal(onApply) {
    const container = document.createElement('div');
    container.innerHTML = '<p>Loading templates...</p>';
    openModal(container, { title: 'Load Template' });

    const { data, error } = await listTemplates();
    if (error) {
        container.innerHTML = '<p>Failed to load templates.</p>';
        return;
    }

    const templates = data?.items || [];
    setTemplates(templates);
    const user = getUser();

    if (templates.length === 0) {
        container.innerHTML = '<p>No templates available. Create one from the Reports page.</p>';
        return;
    }

    container.innerHTML = `
        <div id="template-list" style="display:flex;flex-direction:column;gap:var(--space-3);"></div>
    `;

    const listEl = container.querySelector('#template-list');
    templates.forEach(tpl => {
        const canModify = user && (user.role === 'ADMIN' || tpl.creator_user_id === user.user_id);
        const item = document.createElement('div');
        item.style.cssText = 'display:flex;align-items:center;justify-content:space-between;padding:var(--space-3);border:1px solid var(--color-gray-200);border-radius:var(--radius-md);';
        item.innerHTML = `
            <div>
                <strong>${tpl.template_name}</strong>
                <span class="badge badge-${tpl.template_type === 'Public' ? 'approved' : 'pending'}" style="margin-left:var(--space-2);">${tpl.template_type}</span>
                <div style="font-size:var(--font-size-xs);color:var(--color-gray-500);margin-top:var(--space-1);">${formatDate(tpl.created_at)}</div>
            </div>
            <div style="display:flex;gap:var(--space-2);">
                <button class="btn btn-primary btn-sm load-btn">Load</button>
                ${canModify ? '<button class="btn btn-danger btn-sm delete-btn">Delete</button>' : ''}
            </div>
        `;

        item.querySelector('.load-btn').addEventListener('click', () => {
            setActiveTemplate(tpl);
            closeModal();
            displaySuccess(`Template "${tpl.template_name}" loaded`);
            if (onApply) onApply();
        });

        const deleteBtn = item.querySelector('.delete-btn');
        if (deleteBtn) {
            deleteBtn.addEventListener('click', async () => {
                if (!confirm(`Delete template "${tpl.template_name}"?`)) return;
                const { error: delErr } = await deleteTemplate(tpl.template_id);
                if (delErr) { displayGlobalError('Delete failed'); return; }
                displaySuccess('Template deleted');
                // Refresh list
                openLoadTemplateModal(onApply);
            });
        }

        listEl.appendChild(item);
    });
}

function openSaveTemplateModal(onApply) {
    const { columnConfig } = getReportState();
    const form = document.createElement('form');
    form.innerHTML = `
        <div class="form-group">
            <label class="form-label" for="template_name">Template Name *</label>
            <input type="text" name="template_name" id="template_name" maxlength="100" placeholder="My Report Template" required>
        </div>
        <div class="form-group">
            <label class="form-label">Visibility</label>
            <div style="display:flex;gap:var(--space-4);">
                <label style="display:flex;align-items:center;gap:var(--space-2);">
                    <input type="radio" name="template_type" value="Public" checked> Public
                </label>
                <label style="display:flex;align-items:center;gap:var(--space-2);">
                    <input type="radio" name="template_type" value="Private"> Private
                </label>
            </div>
        </div>
        <p style="font-size:var(--font-size-sm);color:var(--color-gray-500);margin-bottom:var(--space-4);">
            This will save your current column configuration (${columnConfig.filter(c => c.visible).length} visible columns).
        </p>
        <div style="display:flex;gap:var(--space-3);justify-content:flex-end;">
            <button type="button" class="btn btn-secondary" id="cancel-btn">Cancel</button>
            <button type="submit" class="btn btn-primary">Save Template</button>
        </div>
    `;

    openModal(form, { title: 'Save as Template' });

    form.querySelector('#cancel-btn').addEventListener('click', () => closeModal());

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        clearFieldErrors(form);

        const name = form.querySelector('#template_name').value;
        const type = form.querySelector('input[name="template_type"]:checked').value;

        const nameCheck = validateTemplateName(name);
        if (!nameCheck.valid) {
            displayFieldErrors(form, { template_name: nameCheck.message });
            return;
        }

        const { data, error } = await createTemplate({
            template_name: name.trim(),
            template_type: type,
            column_config: columnConfig,
        });

        if (error) {
            displayGlobalError(error.message || 'Failed to save template');
            return;
        }

        closeModal();
        displaySuccess(`Template "${name}" saved`);
        if (onApply) onApply();
    });
}
