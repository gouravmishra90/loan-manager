/**
 * API client — centralized fetch wrapper.
 * Injects JWT Authorization header and handles 401 redirects.
 * All API functions return { data, error } tuples.
 */

import { getToken, clearAuth } from '../state_management/auth_state.js';
import { navigate } from '../router.js';

const API_BASE = 'http://localhost:8000/api/v1';

/**
 * Make an authenticated API request.
 * @param {string} method - HTTP method (GET, POST, PATCH, DELETE)
 * @param {string} path - API path (e.g., '/loans')
 * @param {object|null} body - Request body for POST/PATCH (null for GET/DELETE)
 * @returns {Promise<{data: object|null, error: object|null}>}
 */
export async function apiRequest(method, path, body = null) {
    const token = getToken();
    const headers = {
        'Content-Type': 'application/json',
    };

    if (token) {
        headers['Authorization'] = `Bearer ${token}`;
    }

    const options = {
        method,
        headers,
    };

    if (body && (method === 'POST' || method === 'PATCH' || method === 'PUT')) {
        options.body = JSON.stringify(body);
    }

    try {
        const response = await fetch(`${API_BASE}${path}`, options);

        // Handle 401 — session expired or invalid token
        if (response.status === 401) {
            clearAuth();
            navigate('/login');
            const errorData = await response.json().catch(() => ({}));
            return { data: null, error: errorData };
        }

        // Parse response
        const json = await response.json().catch(() => null);

        if (!response.ok) {
            return { data: null, error: json || { message: `HTTP ${response.status}` } };
        }

        // Success — return data from the envelope
        if (json && json.success && json.data !== undefined) {
            return { data: json.data, error: null };
        }

        return { data: json, error: null };
    } catch (err) {
        return { data: null, error: { message: err.message || 'Network error' } };
    }
}

/**
 * Make a request that returns a binary blob (for file downloads).
 * @param {string} path - API path
 * @param {string} filename - Suggested filename for download
 */
export async function apiDownload(path, filename) {
    const token = getToken();
    const headers = {};

    if (token) {
        headers['Authorization'] = `Bearer ${token}`;
    }

    try {
        const response = await fetch(`${API_BASE}${path}`, { headers });

        if (response.status === 401) {
            clearAuth();
            navigate('/login');
            return;
        }

        if (!response.ok) {
            const errorJson = await response.json().catch(() => ({}));
            return { data: null, error: errorJson };
        }

        const blob = await response.blob();

        // Trigger browser download
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);

        return { data: blob, error: null };
    } catch (err) {
        return { data: null, error: { message: err.message || 'Download failed' } };
    }
}
