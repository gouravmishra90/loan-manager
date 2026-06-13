/**
 * Report Templates API client.
 */
import { apiRequest } from './index.js';

export async function listTemplates() {
    return apiRequest('GET', '/templates/');
}

export async function createTemplate(payload) {
    return apiRequest('POST', '/templates/', payload);
}

export async function getTemplate(id) {
    return apiRequest('GET', `/templates/${id}`);
}

export async function updateTemplate(id, payload) {
    return apiRequest('PATCH', `/templates/${id}`, payload);
}

export async function deleteTemplate(id) {
    return apiRequest('DELETE', `/templates/${id}`);
}
