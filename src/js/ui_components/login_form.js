/**
 * Login form component.
 */
import { login } from '../api_client/auth.js';
import { setAuth } from '../state_management/auth_state.js';
import { navigate } from '../router.js';
import { validateRequired } from '../utils/validators.js';
import { displayGlobalError, clearFieldErrors, displayFieldErrors } from '../utils/error_handler.js';

/**
 * Render the login page into the app container.
 * @param {HTMLElement} containerEl - The #app element
 */
export function renderLoginPage(containerEl) {
    containerEl.innerHTML = `
        <div class="app-layout" style="justify-content: center; align-items: center;">
            <div class="card" style="width: 100%; max-width: 400px;">
                <div class="card-header">
                    <h2>Loan Management System</h2>
                </div>
                <div class="card-body">
                    <form id="login-form">
                        <div class="form-group">
                            <label class="form-label" for="username">Username</label>
                            <input type="text" id="username" name="username" placeholder="Enter your username" required>
                        </div>
                        <div class="form-group">
                            <label class="form-label" for="password">Password</label>
                            <input type="password" id="password" name="password" placeholder="Enter your password" required>
                        </div>
                        <button type="submit" class="btn btn-primary btn-lg" style="width: 100%;">Login</button>
                    </form>
                </div>
            </div>
        </div>
    `;

    const form = containerEl.querySelector('#login-form');
    form.addEventListener('submit', handleLogin);
}

async function handleLogin(e) {
    e.preventDefault();
    const form = e.target;
    clearFieldErrors(form);

    const username = form.querySelector('#username').value.trim();
    const password = form.querySelector('#password').value;

    // Client-side validation
    const errors = {};
    const usernameCheck = validateRequired(username, 'Username');
    if (!usernameCheck.valid) errors.username = usernameCheck.message;
    const passwordCheck = validateRequired(password, 'Password');
    if (!passwordCheck.valid) errors.password = passwordCheck.message;

    if (Object.keys(errors).length > 0) {
        displayFieldErrors(form, errors);
        return;
    }

    // Disable button during request
    const submitBtn = form.querySelector('button[type="submit"]');
    submitBtn.disabled = true;
    submitBtn.textContent = 'Logging in...';

    const { data, error } = await login(username, password);

    if (error) {
        submitBtn.disabled = false;
        submitBtn.textContent = 'Login';
        displayGlobalError(error.message || error.detail?.message || 'Login failed');
        return;
    }

    // Success — store auth and redirect
    setAuth(data.token, data.user);
    navigate('/');
}
