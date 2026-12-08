# Focus Lock Mode (IM2 Project, Group 6)

A Django web app where students plan and run timed focus sessions, and admins can monitor all sessions.
Database: SQLite by default, or PostgreSQL / Supabase.

- **Phase 1 (PD1):** Accounts: register, login/logout, role-based dashboards, profile.
- **Phase 2 (PD2):** Core feature: **Focus Sessions** (create, read, update, delete + workflow).
- **Phase 3 (PD3):** Hardening: validation, security, data integrity, error pages, automated tests.

Roles: **Admin** and **Student**.

## Core feature: Focus Sessions
- **Create** a session with a title, optional category, planned minutes and notes.
- **Read** sessions in a list (filter by status) and on a detail page.
- **Update** a session while it is planned or active.
- **Delete** a session (with a confirmation page).
- **Workflow:** Planned, then *Start focus*, then *Complete* or *Abandon*.
- **Categories:** every student makes their own (e.g. "Math").

### Rules
- Title is required, at least 3 characters.
- Planned time is 5 to 240 minutes.
- Notes are at most 1000 characters.
- Only one active session per student at a time.
- Finished (completed or abandoned) sessions cannot be edited.
- A student cannot have two categories with the same name ("Math" and "math" count as the same).

### Who can do what
| | Student | Admin |
|---|---|---|
| See sessions | only their own | all sessions |
| Create / edit / delete | their own | any session |
| Start / complete / abandon | their own | no (owner only) |

Other people's session URLs return **404**.

## How to run (Windows PowerShell)
```
cd FocusLockMode-Perez-Adrian-Josh-G6
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```
Then open http://127.0.0.1:8000/. A superuser is automatically an Admin. Students register on the Register page.

(macOS / Linux: `python3 -m venv venv` and `source venv/bin/activate`, the rest is the same.)

If port 8000 is blocked, use `python manage.py runserver 8080`.

### Optional: .env file
Copy `.env.example` to `.env` to change the secret key, `DEBUG` or the database.
Without a `.env` file the project runs on SQLite with DEBUG on (fine for school/dev use).

To use PostgreSQL or Supabase, put `DB_ENGINE=postgres` and the `DB_*` values in `.env`, then run `python manage.py migrate` again.

## Pages
| URL | Page |
|---|---|
| `/accounts/register/`, `/accounts/login/` | Register, login |
| `/accounts/dashboard/student/` | Student dashboard |
| `/accounts/dashboard/admin/` | Admin dashboard |
| `/accounts/profile/` | Profile |
| `/focus/` | List of sessions |
| `/focus/new/` | New session |
| `/focus/categories/new/` | New category |

## Hardening (PD3)
- **Validation:** done on the server in the forms and again in the model. HTML `required` is never trusted.
- **Security:** every focus view needs login; ownership/role is checked in the view; start/complete/abandon use POST only; CSRF token on every form; Django ORM only (no raw SQL); secrets come from `.env`.
- **Data integrity:** database constraints for one active session per student and minutes 5-240; unique category name per student; deleting a category keeps its sessions (`SET_NULL`).
- **Error pages:** custom 400, 403, 403 (CSRF), 404 and 500 pages. Django only shows them when `DEBUG=False`.

### See the custom error pages
Set `DEBUG=False` in `.env`, run `python manage.py runserver --insecure` (so the CSS still loads), then open `/focus/999999/`.

## Tests
```
python manage.py test
```
Runs 45 tests (9 accounts + 36 focus). Django makes a temporary test database, so with SQLite there is nothing else to set up.
