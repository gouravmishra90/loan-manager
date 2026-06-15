/**
 * Node.js ESM loader hooks to stub out browser-only modules
 * during testing. This allows us to import portfolio_chart.js
 * (which imports from api_client and uses browser globals)
 * without errors in Node.js.
 */

const STUB_MODULES = {
    // Stub out the API client (uses fetch, document, etc.)
    'reports.js': `
        export async function getMonthlyProjection() {
            return { data: [], error: null };
        }
    `,
    'index.js': `
        export async function apiRequest() { return { data: null, error: null }; }
        export async function apiDownload() { return { data: null, error: null }; }
    `,
    'auth_state.js': `
        export function getToken() { return 'mock-token'; }
        export function clearAuth() {}
    `,
    'router.js': `
        export function navigate() {}
    `
};

export function resolve(specifier, context, nextResolve) {
    // Check if this is one of the browser-only modules we need to stub
    for (const [filename, _] of Object.entries(STUB_MODULES)) {
        if (specifier.endsWith(filename) && !specifier.includes('formatters.js')) {
            return {
                shortCircuit: true,
                url: `data:text/javascript,${encodeURIComponent(STUB_MODULES[filename])}`
            };
        }
    }
    return nextResolve(specifier, context);
}
