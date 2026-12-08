# PD3 Report: Hardening (Focus Lock Mode, Group 6)

## 1. PD2 outstanding issues
> Paste the issues from your PD2 report here, one per row, and mark each Fixed / Not fixed (with the reason).

| # | PD2 issue | Status | How it was fixed / why not |
|---|-----------|--------|----------------------------|
|   |           |        |                            |

## 2. Validation and error handling
| Field / action | Rule | Where it is checked |
|---|---|---|
| Session title | required, 3 to 120 characters | form (`clean_title`) and model validator |
| Planned minutes | whole number, 5 to 240 | form (`clean_planned_minutes`), model validator, database CHECK constraint |
| Notes | at most 1000 characters | form (`clean_notes`) and model validator |
| Category | must be one of the student's own categories | form queryset |
| Category name | required, unique per student ("Math" = "math") | form (`clean_name`) and database unique constraint |
| Start a session | only if it is planned and the student has no other active session | view and database unique constraint |
| Complete / abandon | only if the session is active | view |
| Edit | not allowed once the session is completed or abandoned | view |

- Wrong input shows the form again with an error message under the field. Nothing is saved.
- Success and error messages are shown for every action.
- Unknown or missing ids give the custom 404 page (`get_object_or_404`).
- An unknown `?status=` filter is ignored.
- "No past dates" does not apply: the session form has no date field.

## 3. Security and access control
- All focus views use `@login_required`. Anonymous users are sent to the login page.
- A student only gets their own sessions (`visible_sessions` in `focus/views.py`). Another student's id gives 404, the same as an id that does not exist.
- Admins can see, edit and delete every session. Starting and finishing is owner-only.
- The owner and the status are set by the server, so values forged in the POST data are ignored.
- Start, complete, abandon, delete and logout need POST. A GET on the delete URL only shows the confirmation page.
- CSRF token on every form (Django `CsrfViewMiddleware`).
- Django ORM only. No raw SQL, and no `|safe` on user input.
- `SECRET_KEY`, database login and `DEBUG` come from `.env`, not from the code.
- Cookie / header settings: `X_FRAME_OPTIONS`, `SECURE_CONTENT_TYPE_NOSNIFF`, `SESSION_COOKIE_HTTPONLY`, request size limit, and HTTPS-only cookies when `HTTPS_ONLY=True`.

## 4. Data integrity
| ForeignKey | on_delete | Reason |
|---|---|---|
| `FocusSession.user` | CASCADE | A session is personal data of its student |
| `Category.user` | CASCADE | Categories belong to one student |
| `FocusSession.category` | SET_NULL | Deleting a category must not delete the sessions |

Database constraints: `one_active_session_per_user`, `planned_minutes_between_5_and_240`, `unique_category_per_user`.
Every record is linked to its creator. Every successful POST redirects (so refreshing does not repeat it), and the submit buttons are disabled after the first click to stop double submits.

## 5. Custom error pages
`400.html`, `403.html`, `403_csrf.html`, `404.html`, `500.html` in `templates/`. They show when `DEBUG=False`.

## 6. Automated tests
`python manage.py test` runs 45 tests (9 in `accounts/tests.py`, 36 in `focus/tests.py`).

| Required test | Test class |
|---|---|
| Valid input | `ValidInputTests` |
| Invalid input | `InvalidInputTests` |
| Login required | `LoginRequiredTests` |
| Blocked access to another user's record | `AccessControlTests` |
| Also covered | POST-only and CSRF (`RequestSafetyTests`), error pages (`ErrorPageTests`), constraints and delete rules (`ModelIntegrityTests`) |

Result of the last run: *(paste your terminal output here)*

## 7. Known limitations
- The timer is not enforced by the server: a session stays "active" until the student completes or abandons it.
- No limit on failed login attempts.
- If a session is finished in another browser tab while an edit form is open, the edit can still be submitted once.
- The custom error pages only show when `DEBUG=False`.
