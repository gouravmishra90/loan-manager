/**
 * Reports API client.
 */
import { apiRequest, apiDownload } from './index.js';

export async function getPortfolioStats() {
    return apiRequest('GET', '/reports/portfolio');
}

export async function exportCSV(params = {}) {
    const query = new URLSearchParams();
    if (params.loanIds) query.set('loan_ids', params.loanIds.join(','));
    if (params.columns) query.set('columns', params.columns.join(','));
    const qs = query.toString();
    const timestamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
    return apiDownload(`/reports/export/csv${qs ? '?' + qs : ''}`, `loans_export_${timestamp}.csv`);
}

export async function exportXLSX(params = {}) {
    const query = new URLSearchParams();
    if (params.loanIds) query.set('loan_ids', params.loanIds.join(','));
    if (params.columns) query.set('columns', params.columns.join(','));
    const qs = query.toString();
    const timestamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
    return apiDownload(`/reports/export/xlsx${qs ? '?' + qs : ''}`, `loans_export_${timestamp}.xlsx`);
}

/**
 * Get monthly projection report for a borrower.
 * @param {number|string} borrowerId - The borrower ID
 * @returns {Promise<{data: object|null, error: object|null}>}
 */
export async function getMonthlyProjection(borrowerId) {
    return apiRequest('GET', `/borrowers/${borrowerId}/monthly-projection`);
}

/**
 * Export monthly projection report as Excel (.xlsx).
 * @param {number|string} borrowerId - The borrower ID
 */
export async function exportMonthlyProjectionXLSX(borrowerId) {
    const timestamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
    return apiDownload(
        `/borrowers/${borrowerId}/monthly-projection/export/xlsx`,
        `monthly_projection_${borrowerId}_${timestamp}.xlsx`
    );
}

/**
 * Export monthly projection report as PDF.
 * @param {number|string} borrowerId - The borrower ID
 */
export async function exportMonthlyProjectionPDF(borrowerId) {
    const timestamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
    return apiDownload(
        `/borrowers/${borrowerId}/monthly-projection/export/pdf`,
        `monthly_projection_${borrowerId}_${timestamp}.pdf`
    );
}
