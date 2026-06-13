/**
 * Formatting utilities for display in the UI.
 * Pure functions — no side effects.
 * All monetary values default to INR (Indian Rupees).
 */

/**
 * Format a number as currency in INR.
 * @param {number|string} amount - The amount to format
 * @param {string} locale - Locale for formatting (default: 'en-IN')
 * @param {string} currency - Currency code (default: 'INR')
 * @returns {string} Formatted currency string (e.g., "₹10,00,000.00")
 */
export function formatCurrency(amount, locale = 'en-IN', currency = 'INR') {
    const num = typeof amount === 'string' ? parseFloat(amount) : amount;
    if (isNaN(num)) return '₹0.00';
    return new Intl.NumberFormat(locale, {
        style: 'currency',
        currency: currency,
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
    }).format(num);
}

/**
 * Format an ISO date string for display.
 * @param {string} isoString - ISO date string (e.g., "2025-01-15" or "2025-01-15T10:00:00Z")
 * @param {string} locale - Locale for formatting (default: 'en-IN')
 * @returns {string} Formatted date string (e.g., "15 Jan 2025")
 */
export function formatDate(isoString, locale = 'en-IN') {
    if (!isoString) return '—';
    const date = new Date(isoString);
    if (isNaN(date.getTime())) return '—';
    return new Intl.DateTimeFormat(locale, {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
    }).format(date);
}

/**
 * Format a number as a percentage with optional frequency label.
 * @param {number|string} rate - The rate value (e.g., 6.5 for 6.5%)
 * @param {string} frequency - Rate frequency label (e.g., "ANNUAL", "MONTHLY")
 * @returns {string} Formatted percentage string (e.g., "6.50% Annual")
 */
export function formatPercent(rate, frequency = null) {
    const num = typeof rate === 'string' ? parseFloat(rate) : rate;
    if (isNaN(num)) return '0.00%';
    const pct = `${num.toFixed(2)}%`;
    if (frequency) {
        const label = frequency === 'MONTHLY' ? 'Monthly' : 'Annual';
        return `${pct} ${label}`;
    }
    return pct;
}

/**
 * Format a number with thousands separators (Indian numbering system).
 * @param {number|string} value - The number to format
 * @param {number} decimals - Decimal places (default: 0)
 * @returns {string} Formatted number string
 */
export function formatNumber(value, decimals = 0) {
    const num = typeof value === 'string' ? parseFloat(value) : value;
    if (isNaN(num)) return '0';
    return new Intl.NumberFormat('en-IN', {
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals,
    }).format(num);
}

/**
 * Format a loan status string for display with consistent casing.
 * @param {string} status - Raw status from API (e.g., "Paid_Off")
 * @returns {string} Display-friendly status (e.g., "Paid Off")
 */
export function formatStatus(status) {
    if (!status) return '—';
    return status.replace(/_/g, ' ');
}

/**
 * Format Future Value amount with label.
 * @param {number|string} fv - The future value amount
 * @returns {string} Formatted FV string (e.g., "₹1,34,885.48")
 */
export function formatFutureValue(fv) {
    return formatCurrency(fv);
}

/**
 * Calculate Future Value on the client side.
 * FV = P × (1 + r/n)^(n×t)
 *
 * @param {number} principal - Loan amount
 * @param {number} annualRate - Interest rate (percentage)
 * @param {string} frequency - "MONTHLY" or "ANNUAL"
 * @param {number} termMonths - Loan duration in months
 * @returns {number} Future value
 */
export function calculateFutureValue(principal, annualRate, frequency, termMonths) {
    if (principal <= 0 || termMonths <= 0) return 0;
    if (annualRate <= 0) return principal;

    let annualRateDecimal;
    const n = 12; // Always compound monthly

    if (frequency === 'MONTHLY') {
        // Rate given is monthly; annual = monthly * 12
        annualRateDecimal = (annualRate * 12) / 100;
    } else {
        // Rate given is annual
        annualRateDecimal = annualRate / 100;
    }

    const t = termMonths / 12; // Time in years
    const rateFactor = Math.pow(1 + annualRateDecimal / n, n * t);
    const fv = principal * rateFactor;

    return Math.round(fv * 100) / 100;
}

/**
 * Format interest rate frequency for display.
 * @param {string} frequency - "MONTHLY" or "ANNUAL"
 * @returns {string} Display label
 */
export function formatRateFrequency(frequency) {
    if (frequency === 'MONTHLY') return 'Monthly';
    return 'Annual';
}
