/**
 * Loans API client.
 */
import { apiRequest } from './index.js';

export async function listLoans(params = {}) {
    const query = new URLSearchParams();
    if (params.page) query.set('page', params.page);
    if (params.pageSize) query.set('page_size', params.pageSize);
    if (params.status) query.set('status', params.status);
    if (params.sortBy) query.set('sort_by', params.sortBy);
    if (params.sortDir) query.set('sort_dir', params.sortDir);
    if (params.search) query.set('search', params.search);
    const qs = query.toString();
    return apiRequest('GET', `/loans/${qs ? '?' + qs : ''}`);
}

export async function getLoan(id) {
    return apiRequest('GET', `/loans/${id}`);
}

export async function createLoan(payload) {
    return apiRequest('POST', '/loans/', payload);
}

export async function editLoan(id, payload) {
    return apiRequest('PATCH', `/loans/${id}`, payload);
}

export async function deleteLoan(id) {
    return apiRequest('DELETE', `/loans/${id}`);
}

export async function getAmortization(id) {
    return apiRequest('GET', `/loans/${id}/amortization`);
}

export async function changeLoanStatus(id, newStatus) {
    return apiRequest('POST', `/loans/${id}/status`, { status: newStatus });
}
