/**
 * Client-side validation utilities.
 * Mirrors backend validation rules for instant UI feedback.
 * Each function returns { valid: boolean, message: string }.
 */

export function validatePrincipal(value) {
    const num = parseFloat(value);
    if (isNaN(num) || num <= 0) {
        return { valid: false, message: 'Principal must be greater than 0' };
    }
    return { valid: true, message: '' };
}

export function validateInterestRate(value) {
    const num = parseFloat(value);
    if (isNaN(num) || num < 0) {
        return { valid: false, message: 'Interest rate must be 0 or greater' };
    }
    if (num > 100) {
        return { valid: false, message: 'Interest rate must not exceed 100%' };
    }
    return { valid: true, message: '' };
}

export function validateLoanTerm(value) {
    const num = parseInt(value, 10);
    if (isNaN(num) || num <= 0) {
        return { valid: false, message: 'Loan term must be greater than 0 months' };
    }
    if (num > 360) {
        return { valid: false, message: 'Loan term must not exceed 360 months' };
    }
    return { valid: true, message: '' };
}

export function validatePaymentAmount(value, currentBalance) {
    const num = parseFloat(value);
    if (isNaN(num) || num <= 0) {
        return { valid: false, message: 'Payment amount must be greater than 0' };
    }
    if (currentBalance !== undefined && num > currentBalance) {
        return { valid: false, message: `Payment amount must not exceed current balance ($${currentBalance.toFixed(2)})` };
    }
    return { valid: true, message: '' };
}

export function validateTemplateName(value) {
    if (!value || !value.trim()) {
        return { valid: false, message: 'Template name is required' };
    }
    if (value.trim().length > 100) {
        return { valid: false, message: 'Template name must not exceed 100 characters' };
    }
    return { valid: true, message: '' };
}

export function validateRequired(value, fieldName = 'This field') {
    if (!value || (typeof value === 'string' && !value.trim())) {
        return { valid: false, message: `${fieldName} is required` };
    }
    return { valid: true, message: '' };
}

export function validateDate(value) {
    if (!value) {
        return { valid: false, message: 'Date is required' };
    }
    const date = new Date(value);
    if (isNaN(date.getTime())) {
        return { valid: false, message: 'Invalid date format' };
    }
    return { valid: true, message: '' };
}

export function validateEmail(value) {
    if (!value || !value.trim()) {
        return { valid: true, message: '' }; // Email is optional
    }
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(value)) {
        return { valid: false, message: 'Invalid email format' };
    }
    return { valid: true, message: '' };
}

/**
 * Validate interest rate frequency.
 * @param {string} value - Expected: "MONTHLY" or "ANNUAL"
 * @returns {{ valid: boolean, message: string }}
 */
export function validateInterestRateFrequency(value) {
    if (!value) {
        return { valid: false, message: 'Interest rate frequency is required' };
    }
    if (value !== 'MONTHLY' && value !== 'ANNUAL') {
        return { valid: false, message: 'Frequency must be Monthly or Annual' };
    }
    return { valid: true, message: '' };
}

/**
 * Validate username for user creation.
 * @param {string} value
 * @returns {{ valid: boolean, message: string }}
 */
export function validateUsername(value) {
    if (!value || !value.trim()) {
        return { valid: false, message: 'Username is required' };
    }
    if (value.trim().length < 3) {
        return { valid: false, message: 'Username must be at least 3 characters' };
    }
    return { valid: true, message: '' };
}

/**
 * Validate password for user creation.
 * @param {string} value
 * @returns {{ valid: boolean, message: string }}
 */
export function validatePassword(value) {
    if (!value) {
        return { valid: false, message: 'Password is required' };
    }
    if (value.length < 8) {
        return { valid: false, message: 'Password must be at least 8 characters' };
    }
    return { valid: true, message: '' };
}

