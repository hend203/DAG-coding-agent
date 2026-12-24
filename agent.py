import asyncio, json, pathlib, subprocess, sys
from graphlib import TopologicalSorter

from google import genai
from google.genai import errors

client = genai.Client()          # reads GEMINI_API_KEY
MODEL = "gemini-3.8-flash"
MODELS = [MODEL, "gemini-3.6-flash", "gemini-3.5-flash-lite"]
OUT = pathlib.Path("site").resolve()
STATE = pathlib.Path("state.json")
LIMIT = asyncio.Semaphore(1)     # one request at a time

PLANNER = """You plan websites. Stack: HTML, CSS, JavaScript, Flask, SQLite.
Split the request into small tasks forming a DAG. The first task defines
the DB schema and API contract. Each task writes at most 2 files.
Parallel tasks must not edit the same file.
Entry point is app.py, frontend is in static/ and served by Flask.
Use only flask and the standard library. Read DB_PATH and SECRET_KEY from env,
and create the tables on startup.
Return only JSON:
{"tasks":[{"id":"...","role":"...","instructions":"...","deps":[]}]}"""

WORKER = """You are a {role}. Do only your task and follow the contracts.
Return only JSON: {{"files":{{"path":"content"}},"summary":"..."}}"""


async def ask(system, prompt):
    async with LIMIT:
        for attempt in range(9):
            model = MODELS[attempt % len(MODELS)]
            try:
                r = await client.aio.models.generate_content(
                    model=model, contents=prompt,
                    config={"system_instruction": system,
                            "response_mime_type": "application/json"})
                return json.loads(r.text or "")
            except json.JSONDecodeError:
                if attempt == 8:
                    raise
                print("Bad JSON, retrying")
            except errors.APIError as e:
                if e.code not in (429, 503) or attempt == 8:
                    raise
                print(f"{model}: {e.code}, retrying in 30s")
                await asyncio.sleep(30)


def write(files, protect_tests=False):
    for name, content in files.items():
        path = (OUT / name).resolve()
        if not path.is_relative_to(OUT):
            raise ValueError(f"unsafe path: {name}")
        if protect_tests and path.is_relative_to(OUT / "tests"):
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def read_site():
    return {p.relative_to(OUT).as_posix(): p.read_text(encoding="utf-8")
            for p in OUT.rglob("*")
            if p.suffix in {".py", ".html", ".css", ".js", ".md"}}


async def subagent(task, request, state):
    print("Running:", task["id"])
    res = await ask(
        WORKER.format(role=task["role"]),
        f"Project: {request}\nPlan: {json.dumps(state['plan'])}\n"
        f"Your task: {task['instructions']}\n"
        f"Existing files: {json.dumps(read_site())}")
    write(res["files"])
    state["results"][task["id"]] = res.get("summary", "")
    STATE.write_text(json.dumps(state), encoding="utf-8")


def run_tests():
    r = subprocess.run([
        "docker", "run", "--rm", "--network", "none",
        "--memory", "512m", "--cpus", "1", "--pids-limit", "100",
        "--cap-drop", "ALL", "--read-only", "--tmpfs", "/tmp",
        "-e", "SECRET_KEY=test", "-v", f"{OUT}:/app:ro", "agent-sandbox",
        "timeout", "60", "python", "-m", "pytest", "-q",
        "-p", "no:cacheprovider", "tests"],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode == 0, (r.stdout + r.stderr)[-6000:]


async def main(request):
    OUT.mkdir(exist_ok=True)
    if STATE.exists():                      # resume
        state = json.loads(STATE.read_text(encoding="utf-8"))
    else:
        state = {"plan": await ask(PLANNER, request), "results": {}}
        STATE.write_text(json.dumps(state), encoding="utf-8")

    tasks = {t["id"]: t for t in state["plan"]["tasks"]}
    dag = TopologicalSorter({i: t["deps"] for i, t in tasks.items()})
    dag.prepare()
    while dag.is_active():
        ready = dag.get_ready()
        for i in ready:
            if i not in state["results"]:
                await subagent(tasks[i], request, state)
        dag.done(*ready)

    if "tester" not in state["results"]:
        await subagent({"id": "tester", "role": "tester",
                        "instructions": "Write pytest tests in tests/ using the "
                        "Flask test_client."}, request, state)

    for attempt in range(4):                # up to 3 fixes
        ok, log = run_tests()
        if ok:
            print("Done: all tests passed")
            return
        if attempt == 3:
            break
        print("Fixing, attempt", attempt + 1)
        fix = await ask(
            WORKER.format(role="debugger"),
            f"Project: {request}\nFix the app, not the tests.\n"
            f"Errors:\n{log}\nFiles:\n{json.dumps(read_site())}")
        write(fix["files"], protect_tests=True)
    print("Still failing:\n", log)


if __name__ == "__main__":
    spec = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
    asyncio.run(main(spec))