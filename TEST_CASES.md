# LibraTrack requirement test cases

Use this checklist to verify the application against the supplied project requirements. Run data-changing cases against a disposable local database or use clearly marked test records; do not use a live library database for the overdue-date setup.

## Test environment

1. Start LibraTrack using the setup instructions in `README.md` and open `http://127.0.0.1:5000/`.
2. Create/sign in with the local administrator account.
3. Use unique test values so they do not conflict with existing records, for example ISBN `QA-ISBN-001` and email `qa.reader@example.com`.
4. From the sidebar, use **Books & categories**, **Members**, **Issue & return**, and **Reports**.

Record each result as **Pass**, **Fail**, or **Blocked**, and note the observed result.

## Authentication and access control

| ID | Requirement | Test steps | Expected result | Result |
|---|---|---|---|---|
| AUTH-01 | Initial administrator setup | With an empty test database, open `/setup`, enter a username of 3+ characters and a password of 8+ characters, and submit. | Administrator is created and the app directs to login. No default credentials are used. | Pass |
| AUTH-02 | Password hashing | Inspect the test database `users.password_hash` value after AUTH-01. | Stored value is a hash and does not equal the submitted password. | Pass |
| AUTH-03 | Successful login | Sign in using the administrator credentials from AUTH-01. | Login succeeds and the protected dashboard opens. | Pass |
| AUTH-04 | Wrong password | Submit the correct username with an incorrect password. | Login is rejected with a general error; protected pages remain inaccessible. | Pass |
| AUTH-05 | Access control | In a signed-out browser/session, visit `/dashboard`, `/books`, `/members`, `/loans`, and `/reports`. | Each protected page redirects to login. | Pass |
| AUTH-06 | Logout | Sign in, use **Sign out**, then revisit `/dashboard`. | Session is cleared and dashboard access redirects to login. | pass |
| AUTH-07 | CSRF protection | Submit a POST form without its CSRF token (for example, remove the hidden field in browser developer tools). | Request is rejected with HTTP 400 and no data changes. | Pass |

## Dashboard

Use a test dataset with 3 total physical copies, 2 members, and 2 active loans, one overdue. Verify the values, then change the records and reload.

| ID | Requirement | Test steps | Expected result | Result |
|---|---|---|---|---|
| DASH-01 | Total books/copies | Add books with 2 and 1 copies. Open the dashboard. | Total copies shows 3. | Pass |
| DASH-02 | Available books/copies | Issue 2 of the 3 copies. Reload the dashboard. | Available shows 1. | Pass |
| DASH-03 | Registered members | Register 2 members and reload. | Members shows 2. | Pass |
| DASH-04 | Currently issued books | Leave 2 loans active and reload. | Currently issued shows 2. | Pass |
| DASH-05 | Overdue books | Arrange one active loan with a due date before today (see the overdue setup under Returns). | Overdue shows 1; it excludes returned loans. | Pass |
| DASH-06 | Navigation | Use each sidebar link and the dashboard issue/history links. | Each link opens the intended page. | Pass |

## Book and category management

| ID | Requirement | Test steps | Expected result | Result |
|---|---|---|---|---|
| BOOK-01 | Add and view book | Add a book with title, author, unique ISBN, category, description, and 2 copies. | Book appears in the catalogue with the entered information and 2 available copies. | Pass |
| BOOK-02 | Edit book | Change title, author, description, category, and copy count. | Updated values appear in the catalogue. | pass |
| BOOK-03 | Duplicate ISBN | Add a second book using the ISBN from BOOK-01. | Duplicate is rejected and the existing book remains unchanged. | Pass |
| BOOK-04 | Search title | Search for a distinctive part of the title. | Matching book appears; unrelated books do not. | Pass |
| BOOK-05 | Search author | Search for the author. | Matching book appears. | Pass |
| BOOK-06 | Search ISBN | Search for the ISBN. | Matching book appears. | Pass |
| BOOK-07 | Availability calculation | Issue one copy from a 2-copy book, then reload Books. | Total remains 2 and available becomes 1. | pass |
| BOOK-08 | Copy-count validation | While one copy is actively issued, try editing total copies to 0. | Update is rejected; total copies cannot be below active loans. | Pass |
| BOOK-09 | Safe delete | Try deleting a book with loan history, then a test book with no loan history. | Historical book is retained; book with no history can be deleted. | Pass |
| BOOK-10 | Category management | Add a category, rename it, then delete it. | Category changes are reflected; deleting it leaves associated books uncategorized. | Pass |

## Member management

| ID | Requirement | Test steps | Expected result | Result |
|---|---|---|---|---|
| MEM-01 | Register/view member | Register a member with name, valid unique email, phone, and address. | Member appears with membership date and active status. | Pass |
| MEM-02 | Validate email and required fields | Submit a blank name, malformed email, and duplicate email in separate attempts. | Invalid submissions are rejected; existing records are not overwritten. | Pass |
| MEM-03 | Update member | Change name, email, phone, and address. | Updated details appear in the member list. | Pass |
| MEM-04 | Search member | Search by name, email, and phone. | Matching member appears for each search. | Pass |
| MEM-05 | Membership status | Deactivate then reactivate a member. | Status badge and action button update each time. | Pass |
| MEM-06 | Borrowing history | Click **History** for a member with loans. | Report contains that member's returned and active loan records. | Pass |
| MEM-07 | Preserve history on delete | Try deleting a member with loan history, then a test member with no history. | Historical member is retained; member with no history can be deleted. |Pass |

## Issue management

| ID | Requirement | Test steps | Expected result | Result |
|---|---|---|---|---|
| ISSUE-01 | Issue available copy | Select an active member and book with an available copy, then issue it. | Loan appears in current issues; issue date is today. | Pass |
| ISSUE-02 | 14-day due date | Check the loan created by ISSUE-01. | Due date is exactly 14 days after issue date. | Pass |
| ISSUE-03 | Availability decreases | Reload the catalogue or issue page after ISSUE-01. | Available-copy count decreases by 1. | Pass |
| ISSUE-04 | Block unavailable book | Issue all copies, then try to issue another copy. | No additional loan is created. | Pass |
| ISSUE-05 | Block inactive member | Deactivate a member and try to issue an available book to them. | Issue is rejected. |  Pass|
| ISSUE-06 | Block duplicate active loan | With two copies available, issue a book to a member, then try issuing the same title to that member again. | Second active loan is rejected. | Pass |
| ISSUE-07 | Preserve issue record | Inspect the loans list/history after issuing. | A loan record with member, book, issue date, and due date exists. | Pass |

## Return management and fines

| ID | Requirement | Test steps | Expected result | Result |
|---|---|---|---|---|
| RETURN-01 | Return on due date | Arrange an active test loan whose due date is today and return it. | Return date is saved, status becomes returned, and fine is ₹0. | Pass |
| RETURN-02 | Return early | Arrange a test loan due in the future and return it. | Fine is ₹0. | Pass |
| RETURN-03 | Overdue fine | In a disposable database, set a test loan due date to 3 days ago, then return it. | App reports 3 overdue days and stores a ₹15 fine. | Pass |
| RETURN-04 | Availability after return | Check the book after RETURN-01, -02, or -03. | Returned copy is counted as available. | Pass |
| RETURN-05 | Keep return history | Check member history or the database after return. | Loan remains present with return date, returned status, and fine. | Pass |
| RETURN-06 | Duplicate return | Submit return again for a returned loan. | No second return/fine update occurs; app reports it is already returned or missing. | Pass |

### Setting up an overdue test loan safely

Use only a disposable local database. Create and issue a test loan, note its loan ID, then set its due date to three days ago with SQLite (for example, using DB Browser for SQLite's SQL editor):

```sql
UPDATE loans
SET due_date = date('now', '-3 days')
WHERE id = <test_loan_id> AND return_date IS NULL;
```

Then return it through the app. Do not run this against a live or valuable database.

## Reports and interface

| ID | Requirement | Test steps | Expected result | Result |
|---|---|---|---|---|
| REPORT-01 | Available books report | Open **Reports** from the sidebar, then choose **Available books** from the report-type dropdown above the table (it may currently show Complete inventory). Use one book with copies available and one with all copies issued. | Only books with available copies appear. The option is in the dropdown, not a separate sidebar section. | Pass |
| REPORT-02 | Issued report | Select **Currently issued**. | All active loans appear, including overdue active loans; returned loans do not. | Pass |
| REPORT-03 | Overdue report | Select **Overdue** with one overdue active and one returned-overdue loan. | Only the active overdue loan appears. | Pass |
| REPORT-04 | Member history report | Select a member in **Member history**. | Only that member's loan history appears. | Pass |
| REPORT-05 | Inventory report | Select **Complete inventory**. | All books appear with total and available copies, including fully issued books. | Pass |
| UI-01 | Navigation/forms | Visit the home, dashboard, books, members, loans, and reports pages; use visible buttons and links. | Pages render and internal links/forms target valid app routes. | Pass |
| UI-02 | Responsive layout | Open the app at desktop and narrow/mobile viewport widths. | Sidebar, cards, forms, and tables remain usable without clipped controls. | Pass |

## Result summary

- Passed: 50
- Failed: 0
- Not run: 0
- Blocked: 0
- Notes / defects to fix:

```text
All listed test cases passed in the final regression check.
```
