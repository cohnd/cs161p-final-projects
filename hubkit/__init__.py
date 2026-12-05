"""
hubkit - desktop-side tools for the Student Projects Test Hub.

Modules
    paths     where files and folders live
    repos     GitHub URL parsing and git operations (clone, pull, origin, last commit)
    roster    students.csv: who the students are and their links
    settings  project-settings.json: optional per-project overrides
    manifest  builds projects.json, the data file the web pages read
    server    local web server with the headers the browser runner needs
    cli       the `python hub.py ...` command line

Standard library only (Python 3.8+), so it runs on any lab or student machine.
"""
