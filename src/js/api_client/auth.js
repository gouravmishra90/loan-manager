/**
 * Authentication API client.
 */
import { apiRequest } from './index.js';

export async function login(username, password) {
    return apiRequest('POST', '/auth/login', { username, password });
}

export async function logout() {
    return apiRequest('POST', '/auth/logout');
}

export async function getMe() {
    return apiRequest('GET', '/auth/me');
}
