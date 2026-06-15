/**
 * Borrowers API client.
 * Handles all borrower portfolio API communication.
 */
import { apiRequest } from './index.js';

/**
 * List borrower portfolios with pagination and optional search.
 * @param {object} params - { page, pageSize, search }
 * @returns {Promise<{data: object|null, error: object|null}>}
 */
export async function listBorrowers(params = {}) {
    const query = new URLSearchParams();
    if (params.page) query.set('page', params.page);
    if (params.pageSize) query.set('page_size', params.pageSize);
    if (params.search) query.set('search', params.search);
    const qs = query.toString();
    return apiRequest('GET', `/borrowers/${qs ? '?' + qs : ''}`);
}

/**
 * Get a single borrower's portfolio details including loans.
 * @param {number} id - Borrower ID
 * @returns {Promise<{data: object|null, error: object|null}>}
 */
export async function getBorrower(id) {
    return apiRequest('GET', `/borrowers/${id}`);
}

/**
 * Search borrowers by name (for autocomplete/dropdown).
 * @param {string} query - Search string
 * @returns {Promise<{data: Array|null, error: object|null}>}
 */
export async function searchBorrowers(query) {
    return apiRequest('GET', `/borrowers/search?q=${encodeURIComponent(query)}`);
}

/**
 * Create a new borrower record.
 * @param {object} data - { borrower_name, email, phone, address }
 * @returns {Promise<{data: object|null, error: object|null}>}
 */
export async function createBorrower(data) {
    return apiRequest('POST', '/borrowers/', data);
}

/**
 * Get the latest interest rate for a borrower from their most recent loan.
 * @param {number} id - Borrower ID
 * @returns {Promise<{data: {interest_rate: number, interest_rate_frequency: string}|null, error: object|null}>}
 */
export async function getLatestRate(id) {
    return apiRequest('GET', `/borrowers/${id}/latest-rate`);
}

/**
 * Permanently delete a borrower and all associated records.
 * Requires ADMIN role.
 * @param {number} id - Borrower ID
 * @returns {Promise<{data: object|null, error: object|null}>}
 */
export async function deleteBorrower(id) {
    return apiRequest('DELETE', `/borrowers/${id}`);
}
