# Daily simulation records

Run `python Tools/Operations/restore-days.py` at the repository root to join the 17 segments into `Docs/Operations/days.csv.gz`. The script verifies the SHA-256 value recorded with the original trial and leaves existing files untouched. The game and buyer checks do not require this archive. Running the full study also regenerates it.
