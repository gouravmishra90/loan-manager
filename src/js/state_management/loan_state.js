/**
 * Loan state slice.
 * Manages loan list, current loan detail, pagination, filters, and sort state.
 */

import { createStore } from './store.js';

const loanStore = createStore({
    loans: [],
    currentLoan: null,
    pagination: { page: 1, pageSize: 25, total: 0, totalPages: 0 },
    filters: { status: null, search: '' },
    sortBy: 'loan_id',
    sortDir: 'asc',
    loading: false,
    error: null,
});

// ── Actions ───────────────────────────────────────────────────

export function setLoans(loans, pagination) {
    loanStore.setState({
        loans,
        pagination: pagination || loanStore.getState().pagination,
        loading: false,
        error: null,
    });
}

export function setCurrentLoan(loan) {
    loanStore.setState({ currentLoan: loan, loading: false, error: null });
}

export function setPagination(pagination) {
    loanStore.setState({ pagination });
}

export function setFilters(filters) {
    loanStore.setState({ filters: { ...loanStore.getState().filters, ...filters } });
}

export function setSort(sortBy, sortDir) {
    loanStore.setState({ sortBy, sortDir });
}

export function setLoading(loading) {
    loanStore.setState({ loading });
}

export function setError(error) {
    loanStore.setState({ error, loading: false });
}

// ── Getters ───────────────────────────────────────────────────

export function getLoanState() {
    return loanStore.getState();
}

// ── Subscription ──────────────────────────────────────────────

export function subscribeLoan(listener) {
    return loanStore.subscribe(listener);
}
