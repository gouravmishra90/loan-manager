/**
 * Borrower state slice.
 * Manages borrower portfolio list, selected borrower, pagination, and search.
 */

import { createStore } from './store.js';

const borrowerStore = createStore({
    borrowers: [],
    selectedBorrower: null,
    portfolioDetail: null,
    pagination: { page: 1, pageSize: 25, total: 0, totalPages: 0 },
    searchQuery: '',
    loading: false,
    error: null,
});

// ── Actions ───────────────────────────────────────────────────

export function setBorrowers(borrowers, pagination) {
    borrowerStore.setState({
        borrowers,
        pagination: pagination || borrowerStore.getState().pagination,
        loading: false,
        error: null,
    });
}

export function setSelectedBorrower(borrower) {
    borrowerStore.setState({ selectedBorrower: borrower });
}

export function setPortfolioDetail(detail) {
    borrowerStore.setState({ portfolioDetail: detail, loading: false, error: null });
}

export function setSearchQuery(query) {
    borrowerStore.setState({ searchQuery: query });
}

export function setBorrowerLoading(loading) {
    borrowerStore.setState({ loading });
}

export function setBorrowerError(error) {
    borrowerStore.setState({ error, loading: false });
}

// ── Getters ───────────────────────────────────────────────────

export function getBorrowerState() {
    return borrowerStore.getState();
}

// ── Subscription ──────────────────────────────────────────────

export function subscribeBorrower(listener) {
    return borrowerStore.subscribe(listener);
}
