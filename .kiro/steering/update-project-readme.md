---
inclusion: auto
---

# Update MAIN_PROJECT_README.html on Design Changes

When making significant changes to the Loan Management System, you MUST also update `MAIN_PROJECT_README.html` in the project root to reflect those changes. This file is the single source of truth for the project's architecture, task history, and design decisions.

## What counts as a "significant design change"

- Adding, removing, or renaming API endpoints
- Adding or modifying database tables or columns
- Introducing new backend modules or services
- Adding new frontend pages or major UI components
- Changing the authentication/authorization model
- Modifying the technology stack (new libraries, framework changes)
- Altering the loan status state machine transitions
- Adding or changing user roles and permissions
- Modifying the amortization calculation logic
- Changing the report template access control model
- Adding new system configuration keys

## What to update in MAIN_PROJECT_README.html

Depending on the change, update one or more of these sections:

1. **Stats bar** — Update endpoint count, test count, module count, or bundle size if they changed
2. **Architecture diagram** — If new layers, modules, or communication paths were added
3. **Technology Stack** — If new libraries or tools were introduced
4. **Task Summary table** — Append a new row describing the change
5. **Directory Structure** — If new files or folders were added
6. **Key Design Decisions** — If architectural rationale changed
7. **API Endpoints Overview table** — If endpoints were added, removed, or modified
8. **User Roles table** — If role capabilities changed

## Rules

- Do NOT delete existing task history rows — only append new ones
- Keep descriptions concise (one sentence per task row)
- Use the existing HTML structure and CSS classes (badge-backend, badge-frontend, badge-test)
- Update the "Generated" date at the bottom of the file
- If unsure whether a change is "significant," err on the side of updating the README
