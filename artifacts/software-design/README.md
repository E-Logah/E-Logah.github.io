# Grazioso Salvare Rescue-Animal Dashboard (enhanced)

A Dash web dashboard that helps Grazioso Salvare find dogs suited to water, mountain
or disaster rescue training. Animal records come from the Austin Animal Center data
set stored in MongoDB (database `aac`, collection `animals`).

This is the CS 499 Milestone Two enhancement of my CS 340 Project Two. The original
files are in the `original/` folder next to this one.

## Project layout

| File | Responsibility |
| --- | --- |
| `grazioso/config.py` | Reads settings and credentials from environment variables |
| `grazioso/animal_shelter.py` | MongoDB create, read, update and delete (data access) |
| `grazioso/rescue_rules.py` | The filter rules for each rescue type (business rules) |
| `grazioso/animal_data.py` | Converts results to tables and breed counts |
| `grazioso/dashboard.py` | Page layout and callbacks (user interface) |
| `tests/` | Unit tests that run without a database server |

## Setup

1. Install Python 3.9 or newer and the libraries:
   `pip install -r requirements.txt`
2. Set the database credentials in your terminal (see `.env.example`):
   ```
   export AAC_USER=your_database_user
   export AAC_PASSWORD=your_database_password
   ```
   On Codio, also set `AAC_DASH_HOST=0.0.0.0` so the preview URL can reach the app.
3. Make sure MongoDB is running with the `aac` database loaded.
4. Start the dashboard from this folder:
   `python -m grazioso.dashboard`
5. Open http://127.0.0.1:8050 in a browser. If a logo image (a .png or .jpg with
   "logo" in its name) is in this folder, it is shown at the top of the page.

## Running the tests

From this folder:

```
python -m unittest discover -s tests -t . -v
```

The tests use a small in-memory fake of the database, so they need pymongo and pandas
installed but no MongoDB server.

## What changed from the original

| Area | Original | Enhanced |
| --- | --- | --- |
| Credentials | Hardcoded in the notebook | Read from environment variables; password hidden from logs |
| Structure | One notebook with everything | Separate modules for settings, data access, rules, data handling and interface |
| Errors | Printed, then returned False, [] or 0 | Logged, and database failures raise `ShelterError` so they are different from "no results" |
| `update()` | Accepted an empty filter (would change every document) | Refuses an empty filter, like `delete()` |
| Unknown rescue type | Silently returned every animal | Raises a clear error |
| Dashboard server | `debug=True` on host `0.0.0.0` | Debug off and host `127.0.0.1` by default; both set by environment variables |
| Failure shown to user | Not handled | A message appears on the page when the database cannot be reached |
| Documentation | Docstrings only | Type hints, docstrings, this README |
| Testing | Manual runs only | 38 automated unit tests |
