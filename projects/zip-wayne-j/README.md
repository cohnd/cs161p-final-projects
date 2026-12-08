
# File Integrity Monitoring (FIM)

## Overview
This project is a Python-based File Integrity Monitoring tool
designed to detect changes to files using cryptographic hashing.
The program compares a file's current hash against its original
hash to determine whether its contents have been modified.

## Project Objectives
- Understand how file integrity monitoring works.
- Use SHA-256 hashing to verify file integrity.
- Detect potential file modifications.
- Apply Python programming to real-world cybersecurity concepts.

## Intended Features
- Generate SHA-256 file hashes.
- Establish a baseline hash.
- Compare current hashes against the baseline.
- Notify the user when file integrity has changed.

## Technologies Used
- Python
- Hashlib
- SHA-256
- Git and GitHub

## How It Works
1. The program reads a selected file.
2. A SHA-256 hash is generated as a baseline.
3. The file is checked again and a new hash is generated.
4. The two hashes are compared.
5. If the hashes do not match, a modification is detected.

## Cybersecurity Applications
File integrity monitoring is used by security teams to detect
unauthorized file modifications, identify potential security
incidents, and monitor critical system files.

This project demonstrates a simplified version of the file
integrity monitoring capabilities found in enterprise
security tools.

## Future Improvements
- Monitor multiple files.
- Monitor entire directories.
- Store baseline hashes in a separate file.
- Generate timestamped security alerts.
- Automate periodic integrity checks.

## Project Status
In Development

## Author
Wayne Jamison
Cybersecurity Student

---

Hub note: this README is copied from the GitHub repository (https://github.com/waynejamison/Final-Project). The code on this page was handed in as a zip, because the repository only has the first commit.
