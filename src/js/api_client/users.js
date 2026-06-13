/**
 * Users API client.
 * Handles user management API communication (admin-only operations).
 */
import { apiRequest } from './index.js';

/**
 * Create a new user (admin only).
 * @param {object} data - { username, email, password, role }
 * @returns {Promise<{data: object|null, error: object|null}>}
 */
export async function createUser(data) {
    return apiRequest('POST', '/users/', data);
}

/**
 * List all users (admin only).
 * @returns {Promise<{data: Array|null, error: object|null}>}
 */
export async function listUsers() {
    return apiRequest('GET', '/users/');
}

/**
 * Update a user's role (admin only).
 * @param {number} userId - User ID
 * @param {string} role - New role value
 * @returns {Promise<{data: object|null, error: object|null}>}
 */
export async function updateUserRole(userId, role) {
    return apiRequest('PUT', `/users/${userId}/role`, { role });
}
