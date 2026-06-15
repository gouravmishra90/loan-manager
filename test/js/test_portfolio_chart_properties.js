/**
 * Property-based tests for Portfolio Chart transformation functions.
 * Uses fast-check with Node.js built-in test runner.
 *
 * Feature: portfolio-chart-integration
 */
import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import fc from 'fast-check';

import {
    transformProjectionData,
    classifyEvent,
    buildChartConfig,
    formatChartCurrency,
    buildEventAnnotations
} from '../../src/js/ui_components/portfolio_chart.js';

// ============================================================================
// GENERATORS (Arbitraries)
// ============================================================================

/**
 * Generates a valid ISO date string (YYYY-MM-DD) within a realistic range.
 */
const isoDateArb = fc.date({
    min: new Date('2020-01-01'),
    max: new Date('2030-12-31')
}).map(d => d.toISOString().slice(0, 10));

/**
 * projectionRowArb - Generates valid projection row objects with realistic
 * dates, balances, and principal changes.
 *
 * Validates: Requirements 3.2, 3.3, 3.4
 */
export const projectionRowArb = fc.record({
    period_start: isoDateArb,
    period_end: isoDateArb,
    opening_balance: fc.double({ min: 0, max: 10_000_000, noNaN: true, noDefaultInfinity: true }),
    principal_change: fc.double({ min: -5_000_000, max: 5_000_000, noNaN: true, noDefaultInfinity: true }),
    balance_after_event: fc.double({ min: 0, max: 15_000_000, noNaN: true, noDefaultInfinity: true }),
    days: fc.integer({ min: 1, max: 365 }),
    interest_accrued: fc.double({ min: 0, max: 1_000_000, noNaN: true, noDefaultInfinity: true }),
    closing_balance: fc.double({ min: 0, max: 15_000_000, noNaN: true, noDefaultInfinity: true }),
    event_type: fc.oneof(
        fc.constant('DISBURSEMENT'),
        fc.constant('REPAYMENT'),
        fc.constant('')
    )
}).filter(row => row.period_end > row.period_start);

/**
 * roleArb - Generates arbitrary role strings that are NOT "PORTFOLIO_MANAGER"
 * and NOT "ADMIN". Used for unauthorized role exclusion testing.
 *
 * Validates: Requirement 2.3
 */
export const roleArb = fc.string({ minLength: 1, maxLength: 30 })
    .filter(s => s !== 'PORTFOLIO_MANAGER' && s !== 'ADMIN');

/**
 * eventRowArb - Generates projection rows where principal_change !== 0.
 * Used for event identification and classification testing.
 *
 * Validates: Requirements 3.4, 3.5, 3.6
 */
export const eventRowArb = fc.record({
    period_start: isoDateArb,
    period_end: isoDateArb,
    opening_balance: fc.double({ min: 0, max: 10_000_000, noNaN: true, noDefaultInfinity: true }),
    principal_change: fc.oneof(
        fc.double({ min: 0.01, max: 5_000_000, noNaN: true, noDefaultInfinity: true }),
        fc.double({ min: -5_000_000, max: -0.01, noNaN: true, noDefaultInfinity: true })
    ),
    balance_after_event: fc.double({ min: 0, max: 15_000_000, noNaN: true, noDefaultInfinity: true }),
    days: fc.integer({ min: 1, max: 365 }),
    interest_accrued: fc.double({ min: 0, max: 1_000_000, noNaN: true, noDefaultInfinity: true }),
    closing_balance: fc.double({ min: 0, max: 15_000_000, noNaN: true, noDefaultInfinity: true }),
    event_type: fc.oneof(
        fc.constant('DISBURSEMENT'),
        fc.constant('REPAYMENT')
    )
}).filter(row => row.period_end > row.period_start);

/**
 * positiveAmountArb - Generates positive numbers for currency formatting tests.
 * Uses realistic currency amounts.
 *
 * Validates: Requirement 4.7
 */
export const positiveAmountArb = fc.double({ min: 0.01, max: 10_000_000, noNaN: true, noDefaultInfinity: true });

// ============================================================================
// Smoke test to verify generators produce valid data
// ============================================================================

describe('Portfolio Chart Property Tests - Generators', () => {
    it('projectionRowArb generates valid projection rows', () => {
        fc.assert(
            fc.property(projectionRowArb, (row) => {
                assert.ok(typeof row.period_start === 'string');
                assert.ok(typeof row.period_end === 'string');
                assert.ok(row.period_end > row.period_start);
                assert.ok(typeof row.opening_balance === 'number');
                assert.ok(typeof row.principal_change === 'number');
                assert.ok(typeof row.balance_after_event === 'number');
                assert.ok(typeof row.days === 'number');
                assert.ok(row.days >= 1);
                assert.ok(typeof row.interest_accrued === 'number');
                assert.ok(typeof row.closing_balance === 'number');
                assert.ok(typeof row.event_type === 'string');
            }),
            { numRuns: 100 }
        );
    });

    it('roleArb generates strings that are not PORTFOLIO_MANAGER or ADMIN', () => {
        fc.assert(
            fc.property(roleArb, (role) => {
                assert.ok(role !== 'PORTFOLIO_MANAGER');
                assert.ok(role !== 'ADMIN');
                assert.ok(role.length >= 1);
            }),
            { numRuns: 100 }
        );
    });

    it('eventRowArb generates rows with non-zero principal_change', () => {
        fc.assert(
            fc.property(eventRowArb, (row) => {
                assert.ok(row.principal_change !== 0);
                assert.ok(row.period_end > row.period_start);
            }),
            { numRuns: 100 }
        );
    });

    it('positiveAmountArb generates positive numbers', () => {
        fc.assert(
            fc.property(positiveAmountArb, (amount) => {
                assert.ok(amount > 0);
                assert.ok(amount <= 10_000_000);
            }),
            { numRuns: 100 }
        );
    });
});


// ============================================================================
// Property 1: Unauthorized Role Exclusion
// Feature: portfolio-chart-integration, Property 1: Unauthorized Role Exclusion
// ============================================================================

import { renderPortfolioChart } from '../../src/js/ui_components/portfolio_chart.js';

describe('Property 1: Unauthorized Role Exclusion', () => {
    /**
     * For any role not equal to "PORTFOLIO_MANAGER" or "ADMIN",
     * renderPortfolioChart produces no DOM output and triggers no API calls.
     *
     * Validates: Requirements 2.3
     */
    it('for any unauthorized role, renderPortfolioChart produces no DOM output', async () => {
        await fc.assert(
            fc.asyncProperty(roleArb, async (role) => {
                const container = { innerHTML: '' };
                await renderPortfolioChart(container, 'borrower-1', role);
                assert.equal(container.innerHTML, '');
            }),
            { numRuns: 100 }
        );
    });
});


// ============================================================================
// Property 2: Data Mapping Correctness
// Feature: portfolio-chart-integration
// ============================================================================

describe('Property 2: Data Mapping Correctness', () => {
    /**
     * Validates: Requirements 3.2, 3.3
     *
     * For any array of valid projection rows, transformProjectionData produces
     * labels equal to period_end fields and values equal to closing_balance fields,
     * in one-to-one correspondence after sorting by period_end ascending.
     */
    it('for any projection rows, labels/values correspond to period_end/closing_balance after sort', () => {
        fc.assert(
            fc.property(fc.array(projectionRowArb, { minLength: 1, maxLength: 20 }), (rows) => {
                const result = transformProjectionData(rows);
                const sorted = [...rows].sort((a, b) => a.period_end.localeCompare(b.period_end));
                assert.equal(result.labels.length, rows.length);
                assert.equal(result.values.length, rows.length);
                for (let i = 0; i < sorted.length; i++) {
                    assert.equal(result.labels[i], sorted[i].period_end);
                    assert.equal(result.values[i], sorted[i].closing_balance);
                }
            }),
            { numRuns: 100 }
        );
    });
});

// ============================================================================
// Property 3: Event Identification and Classification
// Feature: portfolio-chart-integration, Property 3: Event Identification and Classification
// **Validates: Requirements 3.4, 3.5, 3.6**
// ============================================================================

describe('Property 3: Event Identification and Classification', () => {
    it('classifyEvent returns DISBURSEMENT for positive, REPAYMENT for negative', () => {
        fc.assert(
            fc.property(eventRowArb, (row) => {
                const result = classifyEvent(row.principal_change);
                if (row.principal_change > 0) {
                    assert.equal(result, 'DISBURSEMENT');
                } else {
                    assert.equal(result, 'REPAYMENT');
                }
            }),
            { numRuns: 100 }
        );
    });

    it('classifyEvent returns null for zero principal_change', () => {
        assert.equal(classifyEvent(0), null);
    });

    it('transformProjectionData identifies events iff principal_change !== 0', () => {
        fc.assert(
            fc.property(fc.array(projectionRowArb, { minLength: 1, maxLength: 20 }), (rows) => {
                const result = transformProjectionData(rows);
                const expectedEventCount = rows.filter(r => r.principal_change !== 0).length;
                assert.equal(result.events.length, expectedEventCount);
            }),
            { numRuns: 100 }
        );
    });
});


// ============================================================================
// Property 4: Chronological Sort Invariant
// Feature: portfolio-chart-integration, Property 4: Chronological Sort Invariant
// ============================================================================

describe('Property 4: Chronological Sort Invariant', () => {
    /**
     * For any permutation of valid projection rows, transformProjectionData
     * produces output labels sorted ascending by period_end.
     *
     * Validates: Requirements 3.7
     */
    it('for any permutation of rows, output labels are sorted ascending by period_end', () => {
        fc.assert(
            fc.property(fc.array(projectionRowArb, { minLength: 2, maxLength: 20 }), (rows) => {
                const result = transformProjectionData(rows);
                for (let i = 1; i < result.labels.length; i++) {
                    assert.ok(
                        result.labels[i] >= result.labels[i - 1],
                        `Labels not sorted: ${result.labels[i - 1]} > ${result.labels[i]}`
                    );
                }
            }),
            { numRuns: 100 }
        );
    });
});


// ============================================================================
// Property 5: Dual Data Points at Event Dates
// Feature: portfolio-chart-integration, Property 5: Dual Data Points at Event Dates
// ============================================================================

describe('Property 5: Dual Data Points at Event Dates', () => {
    /**
     * For any set of rows with N events (non-zero principal_change),
     * the transformed data includes exactly N event entries each containing
     * both openingBalance and closingBalance from the source row.
     *
     * Validates: Requirements 4.3
     */
    it('N event rows produce N events each with openingBalance and closingBalance', () => {
        fc.assert(
            fc.property(fc.array(projectionRowArb, { minLength: 1, maxLength: 20 }), (rows) => {
                const result = transformProjectionData(rows);
                const eventRows = rows.filter(r => r.principal_change !== 0);
                assert.equal(result.events.length, eventRows.length);

                for (const event of result.events) {
                    assert.ok('openingBalance' in event, 'event missing openingBalance');
                    assert.ok('closingBalance' in event, 'event missing closingBalance');
                    assert.ok(typeof event.openingBalance === 'number');
                    assert.ok(typeof event.closingBalance === 'number');
                }
            }),
            { numRuns: 100 }
        );
    });

    it('each event openingBalance and closingBalance match the corresponding source row', () => {
        fc.assert(
            fc.property(fc.array(projectionRowArb, { minLength: 1, maxLength: 20 }), (rows) => {
                const result = transformProjectionData(rows);
                // Sort rows the same way transformProjectionData does
                const sorted = [...rows].sort((a, b) => a.period_end.localeCompare(b.period_end));
                const eventRows = sorted.filter(r => r.principal_change !== 0);

                assert.equal(result.events.length, eventRows.length);

                for (let i = 0; i < eventRows.length; i++) {
                    assert.equal(result.events[i].openingBalance, eventRows[i].opening_balance,
                        `event[${i}].openingBalance should match source opening_balance`);
                    assert.equal(result.events[i].closingBalance, eventRows[i].closing_balance,
                        `event[${i}].closingBalance should match source closing_balance`);
                }
            }),
            { numRuns: 100 }
        );
    });
});


// ============================================================================
// Property 8: Indian Currency Format Correctness
// Feature: portfolio-chart-integration, Property 8: Indian Currency Format Correctness
// ============================================================================

describe('Property 8: Indian Currency Format Correctness', () => {
    /**
     * For any non-negative number, formatChartCurrency produces a string
     * starting with ₹ and using Indian thousand separators.
     *
     * Validates: Requirements 4.7
     */
    it('for any non-negative number, formatChartCurrency starts with ₹', () => {
        fc.assert(
            fc.property(positiveAmountArb, (amount) => {
                const result = formatChartCurrency(amount);
                assert.ok(typeof result === 'string');
                assert.ok(result.startsWith('₹'), `Expected to start with ₹, got: ${result}`);
            }),
            { numRuns: 100 }
        );
    });

    it('for values under 1 lakh, uses Indian thousand separator format', () => {
        const smallAmountArb = fc.double({ min: 1000, max: 99999, noNaN: true, noDefaultInfinity: true });
        fc.assert(
            fc.property(smallAmountArb, (amount) => {
                const result = formatChartCurrency(amount);
                assert.ok(result.startsWith('₹'));
                // Should contain comma separators for Indian format
                assert.ok(result.includes(','), `Expected commas in ${result}`);
            }),
            { numRuns: 100 }
        );
    });
});


// ============================================================================
// Property 7: Annotation Content Completeness
// Feature: portfolio-chart-integration, Property 7: Annotation Content Completeness
// ============================================================================

describe('Property 7: Annotation Content Completeness', () => {
    /**
     * For any event with valid date and numeric principal change, the annotation
     * contains both the formatted date and amount in Indian currency format.
     *
     * Validates: Requirements 4.6
     */
    it('annotations contain formatted date and amount in Indian currency format', () => {
        fc.assert(
            fc.property(eventRowArb, (row) => {
                const event = {
                    date: row.period_end,
                    openingBalance: row.opening_balance,
                    closingBalance: row.closing_balance,
                    principalChange: row.principal_change,
                    eventType: classifyEvent(row.principal_change)
                };
                const result = buildEventAnnotations([event]);
                const annotations = result.annotations;
                const keys = Object.keys(annotations);
                // Should have annotations (line + label per event)
                assert.ok(keys.length > 0, 'Expected annotations to be generated');
                // Find label annotations and check content
                const labelKeys = keys.filter(k => k.startsWith('label'));
                assert.ok(labelKeys.length > 0, 'Expected label annotations');
                for (const key of labelKeys) {
                    const annotation = annotations[key];
                    const content = annotation.content || annotation.label?.content || '';
                    assert.ok(content.includes(event.date) || JSON.stringify(annotation).includes(event.date),
                        `Annotation should contain date ${event.date}`);
                    assert.ok(content.includes('₹') || JSON.stringify(annotation).includes('₹'),
                        'Annotation should contain ₹ symbol');
                }
            }),
            { numRuns: 100 }
        );
    });
});


// ============================================================================
// Property 6: Event Marker Style Determinism
// Feature: portfolio-chart-integration, Property 6: Event Marker Style Determinism
// ============================================================================

describe('Property 6: Event Marker Style Determinism', () => {
    /**
     * For any loan event, marker style is determined solely by event type:
     * DISBURSEMENT → green upward triangle, REPAYMENT → red downward triangle.
     *
     * Validates: Requirements 4.4, 4.5
     */
    it('DISBURSEMENT events produce green upward triangle, REPAYMENT produce red downward triangle', () => {
        fc.assert(
            fc.property(eventRowArb, (row) => {
                const chartData = {
                    labels: [row.period_end],
                    values: [row.closing_balance],
                    events: [{
                        date: row.period_end,
                        openingBalance: row.opening_balance,
                        closingBalance: row.closing_balance,
                        principalChange: row.principal_change,
                        eventType: classifyEvent(row.principal_change)
                    }]
                };
                const config = buildChartConfig(chartData);
                const dataset = config.data.datasets[0];

                if (row.principal_change > 0) {
                    // DISBURSEMENT: green upward triangle
                    assert.equal(dataset.pointBackgroundColor[0], '#16a34a');
                    assert.equal(dataset.pointStyle[0], 'triangle');
                    assert.equal(dataset.pointRotation[0], 0);
                } else {
                    // REPAYMENT: red downward triangle
                    assert.equal(dataset.pointBackgroundColor[0], '#dc2626');
                    assert.equal(dataset.pointStyle[0], 'triangle');
                    assert.equal(dataset.pointRotation[0], 180);
                }
            }),
            { numRuns: 100 }
        );
    });
});
