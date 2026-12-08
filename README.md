# Student Projects Test Hub

A class board for CS 161P final projects. It lists every student with their
repository, demo video and walkthrough video, and runs each project's Python
code in the browser. Nothing is installed on the viewer's computer: Python
([Pyodide](https://pyodide.org)) runs inside the page, and each project's
packages are installed automatically.

## Quick start

Requires Python 3.8+ and git.

```
python hub.py sync     # clone every repository listed in students.csv
python hub.py          # start the hub and open it in your browser
```

On Windows you can double-click `start-hub.bat` instead of the second command.

## Day-to-day tasks

| Task | How |
| --- | --- |
| Add a student | Add a row to `students.csv`, then run `python hub.py sync` |
| Add one from the command line | `python hub.py add https://github.com/OWNER/REPO --name "Student Name"` |
| Add video links | Usually nothing: YouTube links in a student's README are picked up on every refresh (see below). To set or correct one, fill in `demo_video` / `walkthrough_video` in `students.csv`, which always wins. For one video that is both, put `same` in `walkthrough_video`: the demo counts as the walkthrough until the README has a walkthrough link of its own |
| Get students' latest commits | `python hub.py sync --update` |
| Add a project handed in as a .zip | `python hub.py import-zip path/to/project.zip --name "Student Name"`, then commit and push (see below) |
| Fix which file runs, or add packages | Edit `project-settings.json` (see below) |
| Check everything | `python hub.py build` prints a summary of every student and project |

`students.csv` columns: `name, github_url, demo_video, walkthrough_video, status, title`
(`title` is the project name shown on the board; leave it empty to use the repository's name).
The site is public, so names are **first name and last initial** (`Ada L.`).
`add` and `import-zip` shorten a full name for you.
Extra columns are kept and ignored, so you can add your own.

### project-settings.json

The hub guesses each project's entry file (`main.py`, a file with
`if __name__ == "__main__"`, and so on). To override it, add an entry keyed by
the folder name in `projects/`:

```json
{
  "OWNER-REPO": { "entry": "src/app.py", "packages": ["numpy"], "cwd": "root" }
}
```

Fields: `entry`, `title`, `packages` (extra pip names), `cwd` (`"entry"` or
`"root"`), `hidden`.

### Demo and walkthrough videos

On every refresh the hub reads each project's README for YouTube links (every
form: `youtube.com/watch?v=`, `youtu.be/`, `/shorts/`, `/live/`, `/embed/`)
and decides which is which from the words near each link, such as
`[Code Demo](https://youtu.be/...)` or a "Walkthrough" heading above it.
Links in `students.csv` take precedence. `python hub.py build` shows where each
link came from and notes READMEs whose links it couldn't label. The rules are
in `hubkit/videos.py`.

### Project status

Each student's row has a **Status** badge, updated on every refresh:

| Badge | Meaning | Comes from |
| --- | --- | --- |
| Ready for review | finished and ready to try | a line `Status: Ready for review` in the student's README |
| In progress | real code, not marked ready | the code (or `Status: In progress` in the README) |
| Just started | a placeholder that doesn't do anything yet | the code: empty, or a few lines with no `input()`, `if` or loops |

A `status` value in `students.csv` (`ready`, `in progress`, `just started`)
overrides both, e.g. for a zip upload or to correct a badge. The rules are in
`hubkit/progress.py`.

### Projects handed in as a zip

For students who can't get their code onto GitHub:

```
python hub.py import-zip "Downloads\Tide Tracker.zip" --name "Ada L."
git add projects/zip-ada-l
git commit -m "Add Ada L.'s project (zip)"
git push
```

The zip is unpacked into `projects/zip-<student-name>/`. The folder a zip
usually wraps everything in, and clutter such as `__MACOSX`, `__pycache__`
and `.git`, are removed. These folders are committed with the hub (cloned
repositories aren't, since the Pages workflow clones them fresh). The board
shows a **Zip** badge in place of the repository link; it opens the zip's README as a page. Importing again
replaces the earlier upload. Use `--title` to name the project and `--add` for
a student who isn't in `students.csv` yet. If the student also has a
repository in `students.csv`, the board shows whichever is newer: the zip stays
until the repository gets commits after the import date. Once the repository is
the one you want, `projects/zip-<student-name>/` can be deleted.

## Running a project

Open a project from the board. The program starts in a terminal; type answers
to `input()` prompts directly. Useful features:

- **Input tab**: lines typed in automatically, in order, on every run. Good for
  testing the same answers repeatedly.
- **Code tab**: browse the project's files.
- **Output files tab**: files the program wrote (each run starts from the original files).
- **Plots tab**: charts from `plt.show()` and images from `Image.show()`.
- **Stop** (or Ctrl+C) raises `KeyboardInterrupt`, as in a real terminal.

What works: console programs, `input()`, multiple files and folders, reading
and writing files, `time.sleep`, `os.system("cls")`, colours, numpy, pandas,
matplotlib and most pure-Python packages from PyPI. The hub also forgives
Windows habits such as backslashes in paths and mismatched file-name case.

What can't work in a browser: desktop windows (tkinter, turtle, pygame,
PyQt), threads and subprocesses, and network access to sites that don't allow
it. The board flags projects that use these.

## Embedding the board

The board (`index.html`) is designed to sit in an iframe on a course page.
Example projects (`projects/_example-*`) never appear on the board but can be opened at `run.html?p=_example-console`. Inside an iframe the board tightens its layout, opens
**Run** in a new tab (a framed page can't wait for keyboard input), and posts
`{type: "pyhub:height", height}` to the parent so the frame can be sized to fit.

## Publishing on GitHub Pages

Student repositories aren't stored in this repository (`.gitignore` leaves out
everything in `projects/` except the examples). Instead,
`.github/workflows/pages.yml` clones every repository in `students.csv`,
builds `projects.json` and publishes the site. It runs on every push to
`main`, and on demand from the **Actions** tab (*Deploy to GitHub Pages* > *Run
workflow*). a timer outside GitHub starts it every hour (at :23) to pick up new student
commits, because deploys GitHub started from its own `schedule` trigger never
replaced the live site. The timer is a cron job that POSTs to
`/repos/<user>/<repository>/actions/workflows/pages.yml/dispatches` with a
fine-grained token (Actions: read and write, this repository only).

To refresh right away, open the site with `?admin` on the end
(`https://<user>.github.io/<repository>/?admin`). A **Refresh now** link appears
next to the Updated time; it opens the workflow page on GitHub, where **Run
workflow** starts a rebuild. Students don't see it, and only repository owners
can run the workflow. (A button that triggered the build directly would need a
GitHub access token in the page's code, where anyone could copy it.)

One-time setup: in the GitHub repository go to **Settings > Pages** and set
**Source** to **GitHub Actions**. The site appears at
`https://<user>.github.io/<repository>/`.

GitHub Pages can't send the cross-origin isolation headers the runner needs,
so `coi-sw.js` (a service worker) adds them; the first visit reloads the page
once. Any other static host works the same way: run `python hub.py sync`,
remove the `.git` folders inside `projects/`, and publish the folder.

## How it fits together

```
hub.py                 command line: serve | sync | add | build
students.csv           the roster
project-settings.json  optional per-project overrides
projects/              one folder per project: cloned repositories (not committed), zip-* uploads,
                       _example-* demos (hidden from the board)
projects.json          generated by hubkit (not committed); the only data the web pages read
index.html, run.html   the class board and the runner
readme.html            a project's README rendered as a page (the Zip badge opens it)
coi-sw.js              service worker for static hosts (must stay at the root)
.github/workflows/     pages.yml: clones student repos and deploys to GitHub Pages

hubkit/                desktop side (standard library only)
  cli.py               commands; add new ones here
  roster.py            reads/writes students.csv
  repos.py             GitHub URLs, clone/pull
  settings.py          project-settings.json
  manifest.py          builds projects.json (its docstring documents the format)
  uploads.py           projects handed in as a .zip (import-zip)
  videos.py            demo/walkthrough YouTube links found in READMEs
  progress.py          the Status badge: ready / in progress / just started
  server.py            local server with the headers the runner needs

web/
  css/hub.css          all styles
  js/config.js         course title, library versions
  js/lib/              shared helpers: data loading, links, prefs, iframe support
  js/index/main.js     the class board
  js/runner/           the runner page
  js/readme/           the README page; js/lib/markdown.js is its small Markdown renderer
    main.js            controller: wires terminal, sessions and side panel
    session.js         one Python worker per run (a spare is kept warm)
    protocol.js        page <-> worker messages and shared memory
    worker.js          the Web Worker: loads Pyodide, copies files, runs code
    terminal.js, line-input.js, side-panel.js, file-view.js, run-options.js
  python/_pyhub/       Python that runs in the browser next to the student's code
    scan.py            project scanner (also used by hubkit, so one set of rules)
    runtime.py         the API the worker calls
    packages.py, shims.py, execute.py, outputs.py, bridge.py
```

How a run works: the runner starts a Web Worker, which loads Pyodide, copies
the project's files into a virtual folder, installs packages (Pyodide's own
set first, then PyPI via micropip) and runs the entry file with `runpy`.
`input()` blocks on a `SharedArrayBuffer`, which is why the page must be
cross-origin isolated. After each run the worker is discarded and a fresh one
is prepared, so every run starts clean and "run again" is instant.

## Tests

```
python -m unittest discover tests      # desktop tools and scanner
pip install playwright                 # once, for the browser test
python tests/browser_test.py           # runs real programs in Chrome
```
