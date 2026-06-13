/**
 * Loan Management System — Application Entry Point
 * 
 * Bootstraps the app: imports router, initializes auth state from sessionStorage,
 * and registers route handlers pointing to the real UI components.
 */

import { addRoute, setNotFound, startRouter, navigate } from './router.js';
import { renderLoginPage } from './ui_components/login_form.js';
import { renderDashboard, destroyDashboard } from './ui_components/dashboard.js';
import { renderLoanDetail } from './ui_components/loan_detail.js';
import { renderReportView, destroyReportView } from './ui_components/report_view.js';
import { renderBorrowerPortfolio } from './ui_components/borrower_portfolio.js';
import { getAuthState } from './state_management/auth_state.js';

// App mount point
const appEl = document.getElementById('app');

// Track current page for cleanup
let currentDestroy = null;

function cleanupCurrent() {
    if (currentDestroy) {
        currentDestroy();
        currentDestroy = null;
    }
}

// ── Auth guard ────────────────────────────────────────────────
function requireAuth(handler) {
    return (params) => {
        const { isAuthenticated } = getAuthState();
        if (!isAuthenticated) {
            navigate('/login');
            return;
        }
        handler(params);
    };
}

// ── Route handlers ────────────────────────────────────────────

function loginPage() {
    cleanupCurrent();
    renderLoginPage(appEl);
}

function dashboardPage() {
    cleanupCurrent();
    renderDashboard(appEl);
    currentDestroy = destroyDashboard;
}

function loanDetailPage(params) {
    cleanupCurrent();
    renderLoanDetail(appEl, params);
}

function reportsPage() {
    cleanupCurrent();
    renderReportView(appEl);
    currentDestroy = destroyReportView;
}

function borrowerPortfolioPage(params) {
    cleanupCurrent();
    renderBorrowerPortfolio(appEl, params);
}

function notFoundPage() {
    cleanupCurrent();
    appEl.innerHTML = `
        <div class="app-layout" style="justify-content: center; align-items: center;">
            <div class="card" style="max-width: 400px; text-align: center;">
                <div class="card-body">
                    <h2>404 — Page Not Found</h2>
                    <p>The page you're looking for doesn't exist.</p>
                    <a href="#/" class="btn btn-primary">Back to Dashboard</a>
                </div>
            </div>
        </div>
    `;
}

// ── Register routes ───────────────────────────────────────────
addRoute('/login', loginPage);
addRoute('/', requireAuth(dashboardPage));
addRoute('/loans/:id', requireAuth(loanDetailPage));
addRoute('/borrowers/:id', requireAuth(borrowerPortfolioPage));
addRoute('/reports', requireAuth(reportsPage));
setNotFound(notFoundPage);

// ── Bootstrap ─────────────────────────────────────────────────
startRouter();
console.log('Loan Management System initialized');
