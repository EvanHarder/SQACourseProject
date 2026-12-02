# Digital Games Distribution System

CSCI 3060U Software Quality Assurance, Fall 2026, Ontario Tech University
Team: Evan Harder, Muhammad Niazi, Maheen Zahir

A digital game store in two programs:
- **Front End** (C++17): a console terminal. Each session reads the current data files, runs one user's
  transactions and writes a daily transaction file.
- **Back End** (Python 3): runs once a day. It applies every session's transactions to the data files and
  writes the new data files for the next day's Front End.

Since Phase 4 we use another team's Front End (Front End A), as the project requires. Our own Phase 1 to 3
Front End is kept in `old_frontend/` (Git tag `phase3-final`).

## Folder layout
| Folder | Contents |
|---|---|
| `frontend/phase2/` | Front End A source (`src/`), `Makefile` and sample data files (`data/`) |
| `frontend/phase3/` | Front End A tests: `run_tests.sh`, `check_outputs.sh`, `tests/inputs`, `tests/expected`, `tests/data` |
| `backend/` | Python Back End: `main.py`, `models.py`, `data_files.py`, `transaction_file.py`, `processor.py`, `error_log.py` |
| `backend/sample/` | Sample input files for the Back End, with the expected new files in `backend/sample/expected/` |
| `integration/` | Phase 6: `daily.sh`, `weekly.sh`, starting files (`start_data/`), each day's sessions (`sessions/day1` to `day5`) and the results of the last weekly run (`runs/`) |
| `old_frontend/` | Our Phase 1 to 3 Front End and its 155 tests (see `old_frontend/` for its own instructions) |
| `AI_Acknowledgement/` | AI prompt and response history for each phase |

## Requirements
- A C++17 compiler (`g++` or `clang++`) and `make`
- Python 3.8 or newer (standard library only)
- `bash` and `diff` for the test scripts

## Front End

### Build
```
cd frontend/phase2
make            # produces ./frontend
make clean      # deletes build/ and the program
```

### Run
```
./frontend <current_user_accounts> <available_games> <game_collection> <daily_transaction_file>
```
Example with the sample data:
```
./frontend data/users.txt data/games.txt data/collection.txt daily_transaction.atf
```
Type a command, then answer each prompt on its own line. `logout` writes the daily transaction file.
Exit with Ctrl+D (Linux/Mac) or Ctrl+Z then Enter (Windows).

| Command | Prompts | Who can use it |
|---|---|---|
| login | username | anyone, when no one is logged in |
| logout | none | logged-in user |
| create | username, user type (AA, FS, BS, SS, AM) | admin, account manager (an AM cannot create AA) |
| delete | username | admin, account manager (an AM cannot delete AA) |
| sell | game name, price | everyone except BS and AM |
| buy | game name, seller | everyone except SS and AM |
| refund | buyer, seller, amount | admin, account manager |
| addcredit | amount, then username for admins and account managers | logged-in user |
| list | none | logged-in user |
| listaccounts | none | admin, account manager |
| search | query | logged-in user (non-admins don't see admins who aren't selling) |

User types: AA admin, FS full-standard, BS buy-standard, SS sell-standard, AM account manager
(admin privileges, but cannot buy, sell, or create or delete admins).

### Test
```
cd frontend/phase3
./run_tests.sh          # builds the Front End, runs all 161 tests, then checks them
./run_tests.sh am       # only tests whose names start with "am"
```
Each run saves its actual outputs in `outputs/<date>_<time>/`, with `report.txt` (pass/fail per test) and
`failures.txt` (the differences). Expected result: `Total: 161  Passed: 161  Failed: 0`.

## Back End

### Run
```
python3 backend/main.py <accounts> <games> <collection> <merged_transactions> <new_accounts> <new_games> <new_collection>
```
Example with the sample files:
```
python3 backend/main.py backend/sample/accounts.txt backend/sample/games.txt backend/sample/collection.txt backend/sample/merged_transactions.txt new_accounts.txt new_games.txt new_collection.txt
```
Expected output (two transactions in the sample break a rule on purpose):
```
ERROR: refund from selluser to fulluser: insufficient credit.
ERROR: create newuser: username already exists.
```
Check the new files against the expected ones (no output means they match):
```
diff new_accounts.txt backend/sample/expected/new_accounts.txt
diff new_games.txt backend/sample/expected/new_games.txt
diff new_collection.txt backend/sample/expected/new_collection.txt
```
A rule violation (such as a negative balance or a duplicate username) prints `ERROR: <transaction>: <message>`, skips that
transaction and continues. A missing or badly formatted input file prints `ERROR: <file>: line <n>: <problem>`
and stops without writing any new files.

## Daily and Weekly scripts (Phase 6)
The scripts run the Front End and the Back End as two separate programs that only share text files.

**Daily** (one day): runs the Front End once per session file, merges the session transaction files, then runs
the Back End on the merged file.
```
cd integration
./daily.sh sessions/day1 start_data runs/day1
./daily.sh -i sessions/day1 start_data runs/day1     # same, plus one session typed at the keyboard
```
Arguments: the day's session folder (`*.inp`, one file per session), the folder holding the current `users.txt`,
`games.txt` and `collection.txt`, and the output folder. The output folder gets:

| File | Contents |
|---|---|
| `sessions/<name>.atf` | daily transaction file written by that Front End session |
| `sessions/<name>.out` | that session's terminal output |
| `merged_daily_transactions.atf` | every session's transactions, in session order |
| `backend_log.txt` | Back End errors (rule violations found across sessions) |
| `users.txt`, `games.txt`, `collection.txt` | new files for the next day |

**Weekly** (five days): runs the Daily script for days 1 to 5. Day 1 starts from `start_data/`, and each later day
uses the files written by the previous day.
```
cd integration
./weekly.sh             # all five days from the session files
./weekly.sh -i 3        # same, with an extra interactive session on day 3
```
Expected Back End errors in the included week (each one is a rule that only shows up across sessions):
```
Day 2: ERROR: create carol: username already exists.
Day 4: ERROR: refund from alice to buyuser: insufficient credit.
Day 5: ERROR: addcredit richuser: credit would exceed the maximum.
```
The scripts build the Front End with `make` if it hasn't been built. Optional overrides: `FRONTEND=<path>` for the
Front End program and `PYTHON=<command>` for Python.

## Windows notes
- Use the MSYS2 UCRT64 terminal for `make` and the test scripts. Install the tools once with
  `pacman -S --needed make diffutils mingw-w64-ucrt-x86_64-clang`.
- If `g++` crashes, build with clang instead: `export MAKEFLAGS='CXX=clang++ CXXFLAGS=-std=c++17\ -static'`
  before `make` or `./run_tests.sh`.
- Windows programs write `\r\n` line endings, so the tests can report false failures. Strip them from a run and
  re-check it: `sed -i 's/\r$//' outputs/<run>/*.out outputs/<run>/*.atf` then `bash check_outputs.sh outputs/<run>`.
- Run the Back End with `python` instead of `python3`.
- For the Phase 6 scripts in MSYS2, point them at Windows Python if it isn't on the MSYS2 path, for example
  `export PYTHON=/c/ProgramData/anaconda3/python.exe`, and set the `MAKEFLAGS` line above before the first run.