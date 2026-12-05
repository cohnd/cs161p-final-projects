#!/usr/bin/env python3
"""
Student Projects Test Hub - run `python hub.py --help` for commands.

    python hub.py           start the hub in your browser
    python hub.py sync      clone every repository listed in students.csv
"""
import sys

from hubkit.cli import main

if __name__ == "__main__":
    sys.exit(main())
