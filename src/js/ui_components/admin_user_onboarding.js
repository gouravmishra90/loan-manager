/**
 * Admin User Onboarding modal component.
 * Allows ADMIN users to create new user accounts.
 * Only accessible to users with ADMIN role.
 */
import { createUser } from '../api_client/users.js';
import { openModal, closeModal } from './shared/modal.js';
import { validateRequired, validateEmail, validateUsername, validatePassword } from '../utils/validators.js';
import { displayFieldErrors, clearFieldErrors, displaySuccess, displayGlobalError } from '../utils/error_handler.js';
import { getUser } from '../state_management/auth_state.js';

/**
 * Check if current user has admin access.
 * @returns {boolean}
 */
export function isAdmin() {
    const user = getUser();
    return user && user.role === 'ADMIN';
}

/**
 * Open the user onboarding modal.
 * Only succeeds if user is admin.
 * @param {Function} onSuccess - Called after successful user creation
 */
export function openUserOnboardingModal(onSuccess) {
    if (!isAdmin()) {
        displayGlobalError('Access denied: Admin role required');
        return;
    }

    const formEl = buildForm();
    openModal(formEl, { title: 'New User Onboarding', onClose: null });
    attachFormHandler(formEl, onSuccess);
}

function buildForm() {
    const form = document.createElement('form');
    form.id = 'user-onboarding-form';
    form.innerHTML = `
        <div class="form-group">
            <label class="form-label" for="new-username">Username *</label>
            <input type="text" name="username" id="new-username" placeholder="e.g., john_doe" minlength="3" required>
        </div>
        <div class="form-group">
            <label class="form-label" for="new-email">Email *</label>
            <input type="email" name="email" id="new-email" placeholder="user@company.com" required>
        </div>
        <div class="form-group">
            <label class="form-label" for="new-password">Password *</label>
            <input type="password" name="password" id="new-password" placeholder="Minimum 8 characters" minlength="8" required>
        </div>
        <div class="form-group">
            <label class="form-label" for="new-role">Role *</label>
            <select name="role" id="new-role" required>
                <option value="">Select a role...</option>
                <option value="PORTFOLIO_MANAGER">Portfolio Manager</option>
                <option value="ADMIN">Admin</option>
            </select>
        </div>
        <div style="display:flex; gap:var(--space-3); justify-content:flex-end; margin-top: var(--space-4);">
            <button type="button" class="btn btn-secondary" id="cancel-user-btn">Cancel</button>
            <button type="submit" class="btn btn-primary">Create User</button>
        </div>
    `;
    return form;
}

function attachFormHandler(formEl, onSuccess) {
    formEl.querySelector('#cancel-user-btn').addEventListener('click', () => closeModal());

    formEl.addEventListener('submit', async (e) => {
        e.preventDefault();
        clearFieldErrors(formEl);

        const data = Object.fromEntries(new FormData(formEl));

        // Client-side validation
        const errors = {};
        const usernameCheck = validateUsername(data.username);
        if (!usernameCheck.valid) errors.username = usernameCheck.message;

        const emailCheck = validateEmail(data.email);
        if (!emailCheck.valid) errors.email = emailCheck.message;
        if (!data.email || !data.email.trim()) errors.email = 'Email is required';

        const passwordCheck = validatePassword(data.password);
        if (!passwordCheck.valid) errors.password = passwordCheck.message;

        const roleCheck = validateRequired(data.role, 'Role');
        if (!roleCheck.valid) errors.role = roleCheck.message;

        if (Object.keys(errors).length > 0) {
            displayFieldErrors(formEl, errors);
            return;
        }

        // Submit to API
        const result = await createUser({
            username: data.username.trim(),
            email: data.email.trim(),
            password: data.password,
            role: data.role,
        });

        if (result.error) {
            const errMsg = result.error.message || result.error.detail?.message || 'Failed to create user';
            displayGlobalError(errMsg);
            if (result.error.fields || result.error.detail?.fields) {
                displayFieldErrors(formEl, result.error.fields || result.error.detail.fields);
            }
            return;
        }

        closeModal();
        displaySuccess(`User "${data.username}" created successfully with role: ${data.role}`);
        if (onSuccess) onSuccess(result.data);
    });
}
