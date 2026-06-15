/**
 * Portfolio Growth Chart Component.
 * Renders a Chart.js line chart showing portfolio value over time
 * with annotated loan event markers.
 */
import { getMonthlyProjection } from '../api_client/reports.js';
import { formatCurrency } from '../utils/formatters.js';

/**
 * Entry point. Orchestrates the full chart lifecycle.
 * Renders a portfolio growth chart into the given container element.
 *
 * @param {HTMLElement} containerEl - DOM element to render the chart card into
 * @param {string|number} borrowerId - Borrower ID for API call
 * @param {string|null} userRole - Authenticated user's role
 */
export async function renderPortfolioChart(containerEl, borrowerId, userRole) {
    // Access control: only PORTFOLIO_MANAGER or ADMIN may see the chart
    if (userRole !== 'PORTFOLIO_MANAGER' && userRole !== 'ADMIN') {
        return;
    }

    // Create card container matching existing page style (card with header and body)
    containerEl.innerHTML = `
        <div class="card" style="margin-top: var(--space-6);">
            <div class="card-header">
                <h3 style="margin:0;">Portfolio Growth Timeline</h3>
            </div>
            <div class="card-body" id="portfolio-chart-body">
                <p style="text-align:center; padding: var(--space-8); color: var(--color-gray-500);">Loading chart...</p>
            </div>
        </div>
    `;

    const cardBody = containerEl.querySelector('#portfolio-chart-body');

    // Fetch projection data
    let data, error;
    try {
        const result = await getMonthlyProjection(borrowerId);
        data = result.data;
        error = result.error;
    } catch (e) {
        error = { message: e.message || 'Network error' };
    }

    // Handle API error
    if (error) {
        cardBody.innerHTML = `<p style="text-align:center; color: var(--color-danger); padding: var(--space-4);">Unable to load portfolio chart. Please try again later.</p>`;
        return;
    }

    // Handle empty data
    if (!data || !Array.isArray(data) || data.length === 0) {
        cardBody.innerHTML = `<p style="text-align:center; color: var(--color-gray-500); padding: var(--space-4);">No projection data available. Add loans to see portfolio growth.</p>`;
        return;
    }

    // Transform data → build config → render chart
    const chartData = transformProjectionData(data);
    const config = buildChartConfig(chartData);

    // Create canvas for Chart.js rendering
    cardBody.innerHTML = '<canvas id="portfolio-chart-canvas"></canvas>';
    const canvas = cardBody.querySelector('#portfolio-chart-canvas');

    // Instantiate Chart.js (wrapped in try/catch for CDN failure or render errors)
    try {
        new Chart(canvas, config);
    } catch (e) {
        console.error('Portfolio chart rendering failed:', e);
        cardBody.innerHTML = `<p style="text-align:center; color: var(--color-danger); padding: var(--space-4);">Chart rendering failed. Please try refreshing the page.</p>`;
    }
}

// --- Pure transformation functions (exported for testing) ---

/**
 * Converts API response rows into a chart-ready data structure.
 * Sorts rows chronologically, extracts labels/values, and identifies loan events.
 *
 * @param {Array<object>} rows - Raw API response array of projection rows
 * @returns {{labels: string[], values: number[], events: Array<{date: string, openingBalance: number, closingBalance: number, principalChange: number, eventType: string}>}}
 */
export function transformProjectionData(rows) {
    // Sort rows by period_end ascending (lexicographic on ISO dates = chronological)
    const sorted = [...rows].sort((a, b) => a.period_end.localeCompare(b.period_end));

    // Extract labels and values arrays
    const labels = sorted.map(r => r.period_end);
    const values = sorted.map(r => r.closing_balance);

    // Build events array from rows with non-zero principal_change
    const events = sorted
        .filter(r => r.principal_change !== 0)
        .map(r => ({
            date: r.period_end,
            openingBalance: r.opening_balance,
            closingBalance: r.closing_balance,
            principalChange: r.principal_change,
            eventType: classifyEvent(r.principal_change)
        }));

    return { labels, values, events };
}

/**
 * Classifies a principal change value into an event type.
 *
 * @param {number} principalChange - The principal_change value from a projection row
 * @returns {'DISBURSEMENT'|'REPAYMENT'|null} Event type or null if no event
 */
export function classifyEvent(principalChange) {
    if (principalChange > 0) return 'DISBURSEMENT';
    if (principalChange < 0) return 'REPAYMENT';
    return null;
}

/**
 * Produces the full Chart.js configuration object.
 *
 * @param {{labels: string[], values: number[], events: Array<object>}} chartData - Output from transformProjectionData
 * @returns {object} Chart.js configuration object
 */
export function buildChartConfig(chartData) {
    const { labels, values, events } = chartData;

    // Build a Set of event dates for quick lookup
    const eventDateSet = new Set(events.map(e => e.date));

    // Build a map of event date -> event for easy access
    const eventByDate = {};
    for (const evt of events) {
        eventByDate[evt.date] = evt;
    }

    // Configure per-point style arrays for the primary dataset
    const pointStyle = labels.map(label => {
        if (eventDateSet.has(label)) {
            return 'triangle';
        }
        return 'circle';
    });

    const pointRotation = labels.map(label => {
        if (eventDateSet.has(label)) {
            const evt = eventByDate[label];
            return evt.eventType === 'REPAYMENT' ? 180 : 0;
        }
        return 0;
    });

    const pointBackgroundColor = labels.map(label => {
        if (eventDateSet.has(label)) {
            const evt = eventByDate[label];
            return evt.eventType === 'DISBURSEMENT' ? '#16a34a' : '#dc2626';
        }
        return '#2563eb';
    });

    const pointRadius = labels.map(label => {
        if (eventDateSet.has(label)) {
            return 8;
        }
        return 3;
    });

    // Build second overlay dataset for opening_balance scatter at event dates
    const openingBalanceData = labels.map(label => {
        if (eventDateSet.has(label)) {
            return eventByDate[label].openingBalance;
        }
        return null;
    });

    const config = {
        type: 'line',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'Portfolio Value',
                    data: values,
                    borderColor: '#2563eb',
                    backgroundColor: 'rgba(37, 99, 235, 0.1)',
                    pointStyle: pointStyle,
                    pointRotation: pointRotation,
                    pointBackgroundColor: pointBackgroundColor,
                    pointRadius: pointRadius,
                    pointHoverRadius: 6,
                    tension: 0.1,
                    fill: false
                },
                {
                    label: 'Opening Balance (before event)',
                    data: openingBalanceData,
                    showLine: false,
                    pointStyle: 'circle',
                    pointRadius: 5,
                    pointBackgroundColor: 'rgba(107, 114, 128, 0.6)',
                    pointBorderColor: '#6b7280',
                    pointBorderWidth: 1
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                title: {
                    display: true,
                    text: 'Portfolio Growth Timeline'
                },
                annotation: buildEventAnnotations(events),
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            const label = context.dataset.label || '';
                            const value = context.parsed.y;
                            return `${label}: ${formatCurrency(value)}`;
                        }
                    }
                }
            },
            scales: {
                x: {
                    type: 'time',
                    title: {
                        display: true,
                        text: 'Date'
                    }
                },
                y: {
                    title: {
                        display: true,
                        text: 'Portfolio Value (₹)'
                    },
                    ticks: {
                        callback: formatChartCurrency
                    }
                }
            }
        }
    };

    return config;
}

/**
 * Formats a number for chart display (Y-axis ticks, annotations).
 * Uses Indian currency format with ₹ symbol.
 *
 * @param {number} value - The numeric value to format
 * @returns {string} Formatted currency string
 */
export function formatChartCurrency(value) {
    const num = typeof value === 'string' ? parseFloat(value) : value;
    if (isNaN(num)) return '₹0';

    const absValue = Math.abs(num);
    const sign = num < 0 ? '-' : '';

    // Use abbreviated format for large values (lakhs and crores)
    if (absValue >= 1_00_00_000) {
        // Crores: 1,00,00,000+
        const crores = absValue / 1_00_00_000;
        const formatted = crores % 1 === 0 ? crores.toFixed(0) : crores.toFixed(2).replace(/\.?0+$/, '');
        return `${sign}₹${formatted}Cr`;
    }
    if (absValue >= 1_00_000) {
        // Lakhs: 1,00,000+
        const lakhs = absValue / 1_00_000;
        const formatted = lakhs % 1 === 0 ? lakhs.toFixed(0) : lakhs.toFixed(2).replace(/\.?0+$/, '');
        return `${sign}₹${formatted}L`;
    }

    // For smaller values, use full Indian currency format (without decimals for cleaner axis ticks)
    return new Intl.NumberFormat('en-IN', {
        style: 'currency',
        currency: 'INR',
        minimumFractionDigits: 0,
        maximumFractionDigits: 0,
    }).format(num);
}

/**
 * Produces Chart.js annotation plugin configuration for event markers.
 *
 * @param {Array<{date: string, openingBalance: number, closingBalance: number, principalChange: number, eventType: string}>} events - Events from chartData.events
 * @returns {object} Annotation plugin config object
 */
export function buildEventAnnotations(events) {
    const annotations = {};

    events.forEach((event, index) => {
        const color = event.eventType === 'DISBURSEMENT' ? '#16a34a' : '#dc2626';

        // Vertical line annotation from openingBalance to closingBalance
        annotations[`line_${index}`] = {
            type: 'line',
            xMin: event.date,
            xMax: event.date,
            yMin: event.openingBalance,
            yMax: event.closingBalance,
            borderColor: color,
            borderWidth: 2,
            borderDash: [4, 4]
        };

        // Label annotation showing date and formatted principal change
        annotations[`label_${index}`] = {
            type: 'label',
            xValue: event.date,
            yValue: event.closingBalance,
            content: [`${event.date}`, `${formatCurrency(event.principalChange)}`],
            color: color,
            font: {
                size: 11
            },
            position: {
                x: 'start'
            }
        };
    });

    return { annotations };
}
