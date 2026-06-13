# Loan Management System - Requirements Document

## Introduction

The Loan Management System is a web-based application designed to help financial institutions and loan officers manage, track, and service loans efficiently. The system provides a modular architecture with a separate frontend (HTML, CSS, JavaScript) and backend (Python) to enable scalability, maintainability, and independent feature development. Users can view loan portfolios, manage loan data, process payments, and generate reports while maintaining data integrity and security.

## Glossary

- **Loan**: A financial agreement representing borrowed money with defined terms, interest rate, and repayment schedule
- **Borrower**: An individual or entity that has taken out a loan

- **Admin**: A system administrator with full system access and configuration capabilities
- **Portfolio Manager**: A user responsible for end-to-end management of their loan portfolio, including loan creation, editing, payment processing, and status management, as well as generating reports
- **Loan Status**: The current state of a loan (Active, Approved, Pending, Rejected, Paid_Off, Default, Delinquent)
- **Principal**: The original amount of money borrowed
- **Interest_Rate**: The percentage charged on the borrowed amount, typically annual (APR)
- **Payment**: A borrower's remittance toward loan obligations
- **Balance**: The remaining outstanding loan amount
- **Amortization_Schedule**: A detailed payment plan showing principal and interest breakdown per payment period
- **Delinquency**: A loan status indicating missed or late payments
- **Default**: A loan status indicating the borrower has failed to meet contractual obligations
- **API**: Application Programming Interface for communication between frontend and backend
- **Frontend**: User-facing web interface (HTML, CSS, JavaScript)
- **Backend**: Business logic and data processing layer (Python)
- **Database**: Persistent storage system for loan data
- **Authentication**: Process of verifying user identity
- **Authorization**: Process of determining user permissions and access levels
- **Audit_Log**: A record of all system actions and data modifications
- **Report_Template**: A saved configuration defining which columns to display and their order in a report view
- **Public_Template**: A report template accessible and viewable by all authenticated users in the system
- **Private_Template**: A report template visible only to its creator (Portfolio Manager or Admin) and system Admins

## Requirements

### Requirement 1: User Authentication and Authorization

**User Story:** As a Portfolio Manager or Admin, I want to securely log into the system, so that my data and actions are protected and access is restricted based on my role.

#### Acceptance Criteria

1. THE Frontend SHALL display a login form accepting username and password
2. WHEN a user submits login credentials, THE Backend SHALL validate them against stored user records
3. IF credentials are invalid, THEN THE Backend SHALL return an error message within 500ms
4. IF credentials are valid, THEN THE Backend SHALL issue an authentication token valid for 8 hours
5. THE Frontend SHALL store the authentication token securely and include it in all subsequent requests
6. WHEN a user's session expires, THE Frontend SHALL redirect to the login page
7. WHEN a user clicks logout, THE Backend SHALL invalidate the authentication token immediately

**Acceptance Criteria (Authorization)**

8. WHEN a Portfolio Manager accesses the system, THE Backend SHALL verify the user's actual role is PORTFOLIO_MANAGER and grant access to manage their own loans
9. WHEN an Admin accesses the system, THE Backend SHALL grant full access only if both the admin access event occurs AND the user role is verified as ADMIN
10. IF a user attempts to access unauthorized resources, THEN THE Backend SHALL return a 403 Forbidden response

### Requirement 2: Loan Portfolio Viewing

**User Story:** As a Portfolio Manager, I want to view all loans in my portfolio in a dashboard, so that I can monitor loan status and identify action items.

#### Acceptance Criteria

1. THE Frontend Dashboard SHALL display a list of loans with columns: Loan_ID, Borrower_Name, Principal, Interest_Rate, Current_Balance, Status, and Next_Payment_Date
2. WHEN the dashboard page loads, THE Backend SHALL retrieve loans for the authenticated Portfolio Manager within 2 seconds
3. THE Frontend SHALL support sorting loans by any column (ascending and descending)
4. THE Frontend SHALL support filtering loans by Status (Active, Pending, Approved, Paid_Off, Default, Delinquent)
5. THE Frontend SHALL support pagination with configurable page size (10, 25, 50 loans per page)
6. WHEN a user scrolls the loan list, THE Frontend SHALL maintain filter and sort settings
7. THE Frontend SHALL display a summary card showing total portfolio value, number of active loans, and delinquent count

### Requirement 3: Loan Detail View

**User Story:** As a Portfolio Manager, I want to view complete details for a specific loan, so that I can understand all loan terms, history, and current status.

#### Acceptance Criteria

1. WHEN a Portfolio Manager clicks on a loan in the portfolio, THE Frontend SHALL navigate to a detailed loan view page
2. THE Loan_Detail_View SHALL display: Loan_ID, Borrower_Name, Borrower_Contact, Principal, Interest_Rate, Start_Date, Maturity_Date, Current_Balance, Status, Next_Payment_Date, and Last_Payment_Date
3. THE Loan_Detail_View SHALL display the complete Amortization_Schedule in a table format (Payment_Number, Payment_Date, Principal_Payment, Interest_Payment, Remaining_Balance)
4. THE Loan_Detail_View SHALL display payment history with dates, amounts, and payment methods
5. WHEN a Portfolio Manager navigates to the loan detail page, THE Backend SHALL retrieve all loan data and history within 1 second
6. THE Frontend SHALL provide a back button to return to the portfolio view

### Requirement 4: Loan Creation and Editing

**User Story:** As a Portfolio Manager, I want to create new loan records and edit existing loan terms, so that the system reflects accurate loan information for my portfolio.

#### Acceptance Criteria

1. WHEN a Portfolio Manager clicks "Create New Loan", THE Frontend SHALL display a form with fields: Borrower_Name, Borrower_Contact, Principal, Interest_Rate, Loan_Term_Months, and Start_Date
2. WHEN the form is submitted, THE Backend SHALL validate all required fields are populated
3. IF required fields are missing, THEN THE Backend SHALL return specific error messages for each invalid field
4. IF all fields are valid, THEN THE Backend SHALL create a new loan record and generate an Amortization_Schedule
5. THE Backend SHALL calculate the Amortization_Schedule based on Principal, Interest_Rate, and Loan_Term_Months
6. WHEN the loan is successfully created, THE Frontend SHALL display a confirmation message and refresh the portfolio list
7. WHEN a Portfolio Manager clicks "Edit" on a loan, THE Frontend SHALL display a form pre-populated with current loan data
8. WHERE a loan has Status = "Active", THE Backend SHALL restrict edits to notes and contact information only
9. IF all edits are valid, THEN THE Backend SHALL update the loan record and persist changes within 500ms

### Requirement 5: Payment Processing

**User Story:** As a Portfolio Manager or Admin, I want to record loan payments from borrowers, so that payment history is tracked and loan balance is updated.

#### Acceptance Criteria

1. WHEN a Portfolio Manager clicks "Record Payment" on a loan detail page, THE Frontend SHALL display a payment form
2. THE Payment_Form SHALL accept: Payment_Amount, Payment_Date, and Payment_Method (Cash, Check, Bank_Transfer, Credit_Card)
3. WHEN the payment form is submitted, THE Backend SHALL validate that Payment_Amount is greater than zero and less than or equal to Current_Balance
4. IF Payment_Amount is invalid, THEN THE Backend SHALL return an error message
5. IF Payment_Amount is valid, THEN THE Backend SHALL apply the payment to the loan and update Current_Balance
6. THE Backend SHALL calculate interest accrued and update Amortization_Schedule accordingly
7. WHEN a payment is processed, THE Backend SHALL generate a payment receipt and store it in Payment_History
8. WHEN a payment reaches the final payment amount, THE Backend SHALL automatically change loan Status to "Paid_Off"
9. THE Frontend SHALL display a confirmation message with payment details after successful processing

### Requirement 6: Loan Status Management

**User Story:** As a Portfolio Manager or Admin, I want to update loan status to reflect current borrower circumstances, so that the system accurately represents loan health.

#### Acceptance Criteria

1. THE Frontend Loan_Detail_View SHALL display a status dropdown showing available status transitions
2. WHEN a Portfolio Manager changes the loan Status, THE Backend SHALL validate the status transition is legal
3. THE Backend SHALL enforce these status transitions: Pending→Approved or Rejected; Approved→Active; Active→Delinquent, Default, or Paid_Off; Delinquent→Active or Default
4. IF an illegal status transition is attempted, THEN THE Backend SHALL reject the change and return an error message
5. WHEN a loan Status changes to "Delinquent", THE Backend SHALL flag the loan and log the change in Audit_Log
6. WHEN a loan Status changes to "Default", THE Backend SHALL trigger a notification to relevant staff
7. THE Frontend SHALL display status changes with timestamp and user who made the change

### Requirement 7: Amortization Schedule Generation

**User Story:** As a Portfolio Manager, I want to view and generate accurate amortization schedules, so that I understand payment breakdown and can plan payments.

#### Acceptance Criteria

1. WHEN a new loan is created, THE Backend SHALL automatically generate a complete Amortization_Schedule
2. THE Amortization_Schedule SHALL contain one entry per payment period with: Payment_Number, Payment_Date, Opening_Balance, Principal_Payment, Interest_Payment, Total_Payment, and Closing_Balance
3. THE Backend SHALL calculate payments using standard amortization formula ensuring all payments (except possibly the last) are equal
4. THE Backend Calculation_Engine SHALL ensure the final payment equals remaining balance and accrued interest
5. WHEN displayed in the Frontend, THE Amortization_Schedule SHALL be sortable and exportable to CSV
6. WHEN a payment is applied, THE Backend SHALL update the Amortization_Schedule to reflect remaining payments

### Requirement 8: Reporting and Export

**User Story:** As a Portfolio Manager or Admin, I want to generate reports and export loan data in multiple formats, so that I can analyze portfolio performance and easily share data with stakeholders via email or messaging platforms.

#### Acceptance Criteria

1. THE Frontend Reports_Section SHALL provide a "Generate Report" button
2. WHEN a user clicks "Generate Report", THE Backend SHALL compile portfolio statistics including: Total Portfolio Value, Average Interest Rate, Number of Active Loans, Number of Delinquent Loans, and Total Payments Collected This Period
3. THE Frontend SHALL display the report on screen in a formatted table
4. THE Frontend SHALL provide an "Export to CSV" button for all loan lists and reports
5. WHEN a user clicks "Export to CSV", THE Backend SHALL serialize the selected data into CSV format
6. THE Frontend SHALL trigger a browser download of the CSV file with filename: `loans_export_[timestamp].csv`
7. THE Frontend SHALL provide an "Export to Excel" button for all loan lists and reports
8. WHEN a user clicks "Export to Excel", THE Backend SHALL serialize the selected data into Excel format (.xlsx)
9. THE Frontend SHALL trigger a browser download of the Excel file with filename: `loans_export_[timestamp].xlsx`
10. THE Excel_Export SHALL preserve formatting including column headers, data types, and basic styling for professional presentation
11. THE Excel_Export SHALL be compatible with Microsoft Excel 2010 or later and other spreadsheet applications that support .xlsx format

### Requirement 9: Data Validation and Error Handling

**User Story:** As a system user, I want the system to validate my input and provide clear error messages, so that I can correct issues and understand what went wrong.

#### Acceptance Criteria

1. THE Frontend Form_Validator SHALL validate all user input before submission (client-side validation)
2. WHEN a form field is invalid, THE Frontend SHALL display a specific error message next to the field
3. THE Backend Input_Validator SHALL re-validate all data server-side before processing
4. IF server-side validation fails, THEN THE Backend SHALL return HTTP 400 with detailed error messages
5. IF an unexpected error occurs, THEN THE Backend SHALL log the error with a unique Error_ID
6. THE Backend SHALL return HTTP 500 with the Error_ID so users can reference it for support
7. IF data persistence fails, THEN THE Backend SHALL rollback the transaction and return an appropriate error message
8. THE Frontend Error_Handler SHALL display user-friendly error messages (not technical stack traces)

### Requirement 10: Performance and Scalability

**User Story:** As a system administrator, I want the system to perform efficiently under load, so that users have a responsive experience even during peak usage.

#### Acceptance Criteria

1. THE Backend API_Endpoint SHALL respond to portfolio view requests within 2 seconds for portfolios with up to 10,000 loans
2. THE Backend API_Endpoint SHALL respond to loan detail requests within 1 second including full history and amortization schedule
3. THE Backend API_Endpoint SHALL respond to payment processing within 500ms
4. THE Frontend UI SHALL load and render initial dashboard within 3 seconds on standard broadband (5 Mbps)
5. THE Frontend JavaScript Bundle_Size SHALL not exceed 500 KB (gzipped)
6. THE Backend Database_Layer SHALL use indexing on frequently queried columns: Loan_ID, Borrower_ID, Status, and Next_Payment_Date
7. THE Backend API_Endpoint SHALL support pagination to prevent loading entire datasets into memory
8. THE Backend Cache_Layer SHALL cache frequently accessed data (user permissions, loan status lists) for up to 5 minutes

### Requirement 11: Data Persistence and Consistency

**User Story:** As a system user, I want my data to be reliably stored and consistent, so that I can trust the system with important financial information.

#### Acceptance Criteria

1. THE Backend Database SHALL persist all loan data, payments, and transaction history in a structured database
2. WHEN a write operation completes successfully, THE Backend SHALL guarantee the data is persisted to disk
3. IF a transaction fails mid-way, THEN THE Backend Database_Transaction_Manager SHALL rollback all changes to maintain consistency
4. THE Backend SHALL implement optimistic or pessimistic locking to prevent concurrent modification conflicts
5. THE Backend Audit_Log SHALL record all modifications including: User, Action, Timestamp, Old_Value, and New_Value
6. THE Backend Database_Backup_System SHALL create daily backups of all loan data

### Requirement 12: Security and Data Protection

**User Story:** As an admin or security officer, I want the system to protect sensitive financial data, so that borrower information and transactions remain confidential and secure.

#### Acceptance Criteria

1. THE Frontend Communication_Channel SHALL use HTTPS for all data transmission (TLS 1.2 or higher)
2. THE Backend Password_Storage SHALL use salted hashing (bcrypt or similar) for all stored passwords
3. THE Backend Authentication_Token SHALL be cryptographically signed and include expiration
4. THE Backend API_Endpoint SHALL validate authentication token on every request
5. THE Frontend Form_Input SHALL sanitize all user input to prevent injection attacks
6. THE Backend SQL_Query_Handler SHALL use parameterized queries to prevent SQL injection
7. THE Backend Sensitive_Data_Handler SHALL never log passwords, authentication tokens, or full payment information
8. THE Backend API_Endpoint SHALL implement rate limiting: maximum 100 requests per user per minute
9. WHEN a user logs out, THE Frontend SHALL clear all stored tokens and sensitive data from browser storage

### Requirement 13: Modular Architecture

**User Story:** As a developer, I want the system to have clear separation between frontend and backend, so that I can develop, test, and maintain components independently.

#### Acceptance Criteria

1. THE Frontend Code_Structure SHALL organize JavaScript into modules: UI_Components, API_Client, State_Management, and Utils
2. THE Backend Code_Structure SHALL organize Python into modules: API_Server, Business_Logic, Data_Access, and Utils
3. THE Frontend API_Client_Module SHALL encapsulate all HTTP communication with the backend
4. THE Backend API_Server SHALL expose RESTful endpoints for all system operations
5. THE Frontend and Backend SHALL communicate solely through well-defined API contracts
6. THE Backend API_Server SHALL return structured JSON responses with consistent error format
7. THE Backend API_Documentation SHALL be maintained and accessible (e.g., via OpenAPI/Swagger)
8. THE Frontend and Backend deployment SHALL be independent and not coupled

### Requirement 14: UI/UX Design and Usability

**User Story:** As a user, I want the interface to be intuitive and easy to navigate, so that I can accomplish tasks efficiently without extensive training.

#### Acceptance Criteria

1. THE Frontend Application_Layout SHALL use a consistent navigation header on all pages
2. THE Frontend Dashboard_View SHALL prominently display key metrics and action items
3. THE Frontend Forms SHALL group related fields logically and provide helpful placeholder text
4. THE Frontend Page_Navigation SHALL include breadcrumbs or a clear indication of current location
5. THE Frontend Button_Labels SHALL be clear and action-oriented (e.g., "Record Payment" instead of "Submit")
6. THE Frontend Error_Messages SHALL use plain language and suggest corrective actions
7. THE Frontend Application_Theme SHALL use consistent colors, fonts, and spacing throughout
8. THE Frontend Responsive_Design SHALL function properly on desktop (1920x1080), tablet (768x1024), and mobile (375x667) viewports

### Requirement 15: System Configuration and Customization

**User Story:** As an admin, I want to configure system settings and customize behavior, so that the system can adapt to organizational policies.

#### Acceptance Criteria

1. THE Backend Configuration_System SHALL support configurable settings: Default_Interest_Rate, Payment_Due_Day, Default_Loan_Term_Months, and Delinquency_Threshold_Days
2. THE Backend Configuration_Manager SHALL load settings from a configuration file at startup
3. THE Backend Configuration_System SHALL allow admins to view current settings in the Frontend
4. WHERE a setting change is made by an admin, THE Backend SHALL validate the new value before accepting
5. THE Backend Configuration_Change_Log SHALL record all configuration modifications with timestamp and user
6. WHEN configuration is changed, THE Backend SHALL apply changes without requiring system restart


### Requirement 16: Customizable Report Views and Templates

**User Story:** As any system user, I want to customize which columns are displayed in reports and save my preferred view configurations as templates, so that I can quickly access relevant data and share useful report formats with my team.

#### Acceptance Criteria

**Column Customization:**

1. THE Frontend Reports_Section SHALL provide a "Customize Columns" button accessible to all authenticated users
2. WHEN a user clicks "Customize Columns", THE Frontend SHALL display a column configuration interface showing all available columns with checkboxes
3. THE Frontend Column_Configuration_Interface SHALL allow users to check or uncheck columns to show or hide them in the report view
4. THE Frontend Column_Configuration_Interface SHALL support drag-and-drop functionality to reorder columns
5. WHEN a user drags a column to a new position, THE Frontend SHALL update the column order in real-time preview
6. WHEN a user applies column customization, THE Frontend SHALL immediately update the report view to reflect the selected columns and their order
7. THE Frontend SHALL persist the user's current column configuration in the session until they log out or reset the view

**Template Management - Creation and Naming:**

8. THE Frontend Reports_Section SHALL provide a "Save as Template" button
9. WHEN a user clicks "Save as Template", THE Frontend SHALL display a form requesting: Template_Name and Template_Type (Public or Private)
10. THE Frontend Template_Form SHALL validate that Template_Name is not empty and does not exceed 100 characters
11. WHEN a user saves a template, THE Backend SHALL store the template configuration including: Template_Name, Template_Type, Column_Selection, Column_Order, Creator_User_ID, and Creation_Timestamp
12. THE Backend SHALL assign a unique Template_ID to each saved template

**Template Visibility and Access Control:**

13. WHEN a user creates a Public_Template, THE Backend SHALL make the template accessible to all authenticated users in the system
14. WHEN a user creates a Private_Template, THE Backend SHALL restrict access so that only the template creator and users with Admin role can view and use the template
15. WHERE a user has role = "Portfolio Manager" AND did not create a specific Private_Template, THE Backend SHALL prevent them from viewing that Private_Template
16. WHERE a user has role = "Admin", THE Backend SHALL grant access to view and use all templates (both Public and Private)
17. THE Frontend Template_List SHALL display only templates the current user is authorized to view based on their role and template ownership

**Template Application and Usage:**

18. THE Frontend Reports_Section SHALL provide a "Load Template" button
19. WHEN a user clicks "Load Template", THE Frontend SHALL display a list of available templates filtered by access permissions
20. THE Frontend Template_List SHALL display template details: Template_Name, Template_Type, Creator_Name (for Public templates), and Creation_Date
21. WHEN a user selects and applies a template, THE Frontend SHALL load the saved column configuration and update the report view immediately
22. THE Backend SHALL retrieve the template configuration within 500ms

**Template Management - Editing and Deletion:**

23. WHERE a user views a template they created, THE Frontend SHALL display "Edit" and "Delete" buttons
24. WHERE a user has role = "Admin", THE Frontend SHALL display "Edit" and "Delete" buttons for all templates
25. WHEN a user edits a template, THE Frontend SHALL allow modification of Template_Name, Template_Type, Column_Selection, and Column_Order
26. WHEN a template is updated, THE Backend SHALL persist changes and update the Last_Modified_Timestamp
27. WHEN a user deletes a template, THE Backend SHALL remove the template from the database and confirm deletion within 500ms
28. IF a user attempts to edit or delete a template they do not own and they are not an Admin, THEN THE Backend SHALL return a 403 Forbidden response
