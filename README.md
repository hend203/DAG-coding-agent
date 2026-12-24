# DAG Coding Agent + NTI Training Website

A small coding agent that splits a website spec into a DAG of tasks, runs each
task with an LLM subagent, then tests the result inside a Docker sandbox.
The `site/` folder holds a training website for NTI built with it, with some
manual fixes.

> Educational project. Not an official NTI website; some content is placeholder
> or AI-generated and has not been verified.

## How the agent works

```mermaid
flowchart TD
    A[spec.md] --> B[Planner LLM]
    B --> C[DAG of tasks]
    C --> D[Subagents, run in dependency order]
    D --> E[Tester subagent]
    E --> F{Tests pass in Docker?}
    F -- No, up to 3 times --> G[Debugger subagent]
    G --> F
    F -- Yes --> H[Done]
```

Progress is saved in `state.json`, so a stopped run can resume.

## Website features

- Arabic RTL landing page
- Course catalog with search and category filter
- Register, login and logout
- Student dashboard with enrollments
- Admin dashboard to manage courses and view enrollments

**Stack:** HTML, CSS, JavaScript, Flask, SQLite, Docker, Gemini API

## Screenshots

### Landing page
![Landing page](screenshots/landing.png)

### Courses
![Courses](screenshots/courses.png)

### Login
![Login](screenshots/login.png)

### Student dashboard
![Student dashboard](screenshots/student.png)

### Admin dashboard
![Admin dashboard](screenshots/admin.png)

## Run the website with Docker

Requires Docker Desktop. Commands are for PowerShell.

```powershell
docker build -t agent-sandbox .
docker run --rm -p 127.0.0.1:8000:5000 -e SECRET_KEY=dev-only -e ADMIN_EMAIL=admin@example.com -e ADMIN_PASSWORD=change-me-123 -v "${PWD}/site:/app:ro" agent-sandbox flask --app app run --host 0.0.0.0
```

Open http://localhost:8000. The admin credentials above are for local testing
only. Data is deleted when the container stops.

## Run the website without Docker

Requires Python. The code runs directly on your machine, without isolation.

```powershell
pip install flask
cd site
$env:SECRET_KEY="dev-only"
$env:ADMIN_EMAIL="admin@example.com"
$env:ADMIN_PASSWORD="change-me-123"
flask --app app run --port 8000
```

Open http://localhost:8000. Data is saved in a local database file and stays
after you stop the server.

## Run the tests

```powershell
docker run --rm --network none -e SECRET_KEY=test -v "${PWD}/site:/app:ro" agent-sandbox python -m pytest -q -p no:cacheprovider tests
```

## Run the agent

```powershell
pip install google-genai
$env:GEMINI_API_KEY="your-key"
python agent.py spec.md
```

To build a new project, use a copy of this folder without `site/` and
`state.json`.

## Known limitations

- The contact form does not send messages.
- Uses the Flask development server; not ready for production.
- The agent runs tasks one at a time to respect free API limits.
