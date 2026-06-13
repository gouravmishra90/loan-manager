/**
 * Payments API client.
 */
import { apiRequest } from './index.js';

export async function listPayments(loanId) {
    return apiRequest('GET', `/loans/${loanId}/payments`);
}

export async function recordPayment(loanId, payload) {
    return apiRequest('POST', `/loans/${loanId}/payments`, payload);
}

export async function getPayment(loanId, paymentId) {
    return apiRequest('GET', `/loans/${loanId}/payments/${paymentId}`);
}
