/**
 * Authentication state slice.
 * Manages token storage in sessionStorage and user info in memory.
 */

import { createStore } from './store.js';

const authStore = createStore({
    token: sessionStorage.getItem('token') || null,
    user: JSON.parse(sessionStorage.getItem('user') || 'null'),
    isAuthenticated: sessionStorage.getItem('token') !== null,
});

/**
 * Set authentication state after successful login.
 * Persists token and user to sessionStorage.
 * @param {string} token - JWT token
 * @param {object} user - User info { user_id, username, role }
 */
export function setAuth(token, user) {
    sessionStorage.setItem('token', token);
    sessionStorage.setItem('user', JSON.stringify(user));
    authStore.setState({ token, user, isAuthenticated: true });
}

/**
 * Clear authentication state on logout or session expiry.
 * Removes token and user from sessionStorage.
 */
export function clearAuth() {
    sessionStorage.removeItem('token');
    sessionStorage.removeItem('user');
    authStore.setState({ token: null, user: null, isAuthenticated: false });
}

/**
 * Get current auth state.
 * @returns {{ token: string|null, user: object|null, isAuthenticated: boolean }}
 */
export function getAuthState() {
    return authStore.getState();
}

/**
 * Get the current token (convenience).
 * @returns {string|null}
 */
export function getToken() {
    return authStore.getState().token;
}

/**
 * Get the current user (convenience).
 * @returns {object|null}
 */
export function getUser() {
    return authStore.getState().user;
}

/**
 * Subscribe to auth state changes.
 * @param {Function} listener - Called with new auth state
 * @returns {Function} Unsubscribe function
 */
export function subscribeAuth(listener) {
    return authStore.subscribe(listener);
}
