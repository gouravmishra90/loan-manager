/**
 * Report state slice.
 * Manages portfolio stats, column configuration, templates, and active template.
 */

import { createStore } from './store.js';

// Default column configuration for reports
const DEFAULT_COLUMNS = [
    { key: 'loan_id', label: 'Loan ID', order: 0, visible: true },
    { key: 'borrower_name', label: 'Borrower', order: 1, visible: true },
    { key: 'principal', label: 'Principal', order: 2, visible: true },
    { key: 'interest_rate', label: 'Rate (%)', order: 3, visible: true },
    { key: 'current_balance', label: 'Balance', order: 4, visible: true },
    { key: 'status', label: 'Status', order: 5, visible: true },
    { key: 'next_payment_date', label: 'Next Payment', order: 6, visible: true },
    { key: 'start_date', label: 'Start Date', order: 7, visible: false },
    { key: 'maturity_date', label: 'Maturity', order: 8, visible: false },
    { key: 'loan_term_months', label: 'Term (Months)', order: 9, visible: false },
    { key: 'borrower_email', label: 'Email', order: 10, visible: false },
    { key: 'borrower_phone', label: 'Phone', order: 11, visible: false },
    { key: 'notes', label: 'Notes', order: 12, visible: false },
];

const reportStore = createStore({
    portfolioStats: null,
    columnConfig: [...DEFAULT_COLUMNS],
    templates: [],
    activeTemplate: null,
    loading: false,
});

// ── Actions ───────────────────────────────────────────────────

export function setStats(stats) {
    reportStore.setState({ portfolioStats: stats, loading: false });
}

export function setColumnConfig(config) {
    reportStore.setState({ columnConfig: config });
}

export function resetColumnConfig() {
    reportStore.setState({ columnConfig: [...DEFAULT_COLUMNS] });
}

export function setTemplates(templates) {
    reportStore.setState({ templates });
}

export function setActiveTemplate(template) {
    reportStore.setState({ activeTemplate: template });
    if (template && template.column_config) {
        // Apply template's column configuration
        const config = typeof template.column_config === 'string'
            ? JSON.parse(template.column_config)
            : template.column_config;
        reportStore.setState({ columnConfig: config });
    }
}

export function setReportLoading(loading) {
    reportStore.setState({ loading });
}

// ── Getters ───────────────────────────────────────────────────

export function getReportState() {
    return reportStore.getState();
}

export function getVisibleColumns() {
    const { columnConfig } = reportStore.getState();
    return columnConfig
        .filter(col => col.visible)
        .sort((a, b) => a.order - b.order);
}

export function getDefaultColumns() {
    return [...DEFAULT_COLUMNS];
}

// ── Subscription ──────────────────────────────────────────────

export function subscribeReport(listener) {
    return reportStore.subscribe(listener);
}
