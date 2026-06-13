/**
 * Hash-based client-side router.
 * 
 * Routes are registered as patterns that map to handler functions.
 * Supports path parameters (e.g., #/loans/:id).
 */

const routes = [];
let notFoundHandler = null;

/**
 * Register a route pattern with a handler function.
 * @param {string} pattern - Route pattern (e.g., '/loans/:id')
 * @param {Function} handler - Function called with matched params when route is active
 */
export function addRoute(pattern, handler) {
    const paramNames = [];
    const regexStr = pattern.replace(/:(\w+)/g, (_, name) => {
        paramNames.push(name);
        return '([^/]+)';
    });
    const regex = new RegExp(`^${regexStr}$`);
    routes.push({ regex, paramNames, handler });
}

/**
 * Register a handler for unmatched routes.
 */
export function setNotFound(handler) {
    notFoundHandler = handler;
}

/**
 * Navigate to a new hash route.
 * @param {string} path - Route path (without #)
 */
export function navigate(path) {
    window.location.hash = `#${path}`;
}

/**
 * Get the current route path from the hash.
 */
export function getCurrentPath() {
    return window.location.hash.slice(1) || '/';
}

/**
 * Resolve the current hash and call the matching route handler.
 */
function resolve() {
    const path = getCurrentPath();

    for (const route of routes) {
        const match = path.match(route.regex);
        if (match) {
            const params = {};
            route.paramNames.forEach((name, index) => {
                params[name] = match[index + 1];
            });
            route.handler(params);
            return;
        }
    }

    if (notFoundHandler) {
        notFoundHandler();
    }
}

/**
 * Start listening for hash changes and resolve the initial route.
 */
export function startRouter() {
    window.addEventListener('hashchange', resolve);
    resolve();
}
