# FocusLockMode

Focus Lock Mode is a web application that helps students stay on task by planning, starting, and finishing focus sessions. Administrators can monitor all student sessions.

## Live Deployment
**URL:** [https://focuslockmode-perez-adrian-josh-g6.onrender.com](https://focuslockmode-perez-adrian-josh-g6.onrender.com)

## Test Accounts
Use these accounts to test the system. (Do not use a real password).
*   **Admin:** `testadmin` / `Test@12345`
*   **Student:** `teststudent` / `Test@12345`

## Tech Stack
*   **Backend:** Python 3.14.10 (Render), Django 6.1.3
*   **Database:** PostgreSQL (Supabase)
*   **Server:** Gunicorn, WhiteNoise (for static files)
*   **Hosting:** Render

## Features
*   **Accounts:** Registration, login, logout, profile management (with photo upload).
*   **Roles:** Role-based dashboards (Admin and Student). Access control is enforced on the server.
*   **Focus Sessions:** Create, view, edit, delete, start, complete, and abandon focus sessions.
*   **Categories:** Students can create custom categories for their sessions.
*   **Security:** CSRF protection, server-side validation, HTTPS-only cookies, custom error pages (400, 403, 404, 500), and database constraints (one active session per user).

## Deployment Steps (Render + Supabase)
1.  **Database:** Create a PostgreSQL database on Supabase. Get the pooler connection details (IPv4).
2.  **Render Web Service:** Create a new Web Service pointing to this GitHub repository (branch: `main`).
3.  **Build Command:** 
    `pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate`
4.  **Start Command:** 
    `gunicorn config.wsgi:application`
5.  **Environment Variables:** Add the following in Render:
    *   `SECRET_KEY` (A long random string)
    *   `DEBUG` (False)
    *   `HTTPS_ONLY` (True)
    *   `DB_ENGINE` (postgres)
    *   `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_SSLMODE` (from Supabase)
    *   `ALLOWED_HOSTS` (Your Render URL)
    *   `CSRF_TRUSTED_ORIGINS` (Your Render URL with https://)
