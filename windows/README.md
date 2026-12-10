# Study Planner — Windows Desktop

A local desktop study planner built with **Python, PySide6 and SQLite**. The Windows interface follows the mobile app's card-based layout and keeps all study data on the computer.

## Features

- **Add Study**: select a date, enter hours and minutes for each subject, and save multiple subjects at once.
- **Recent activity**: compact 18-week activity heatmap; click a day to inspect, edit or delete its records.
- **Study goals**: optional daily, weekly or monthly target with current-week progress.
- **Timer**: choose a subject, start/pause/resume, then save or discard the session.
- **Subjects**: add, rename and delete subjects. Past records remain available in reports after a subject is deleted.
- **Reports**: date presets, subject distribution, totals, averages, most/least studied subjects and weekly goal achievement.
- **PDF reports**: save a localized Persian or English PDF containing the selected-period subject distribution, a 12-month chart, subject-by-month table and study trend. The PDF is generated locally using Qt; no Premium account or server is required.
- **Edit Logs**: browse a date's saved records and edit or delete them.
- **Dark and light themes**, Persian RTL and English LTR.

The app does not use a profile, phone number, Premium subscription, support service, authentication or remote server.

## Requirements

- Python 3.10 or newer
- PySide6 6.6 or newer

## Install

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux / macOS
source venv/bin/activate

pip install -r requirements.txt
```

## Run

```bash
python main.py
```

The SQLite database `study_planner.db` is created automatically next to the source files (or next to the executable when packaged). Existing subject and study-log tables are preserved; the app adds a small local settings table for study goals.

## Navigation

The four main sections are available from the bottom navigation bar: Add Study, Timer, Reports and Subjects. Use the menu button in the header to open **Edit Logs**. Language and theme controls remain in the header.

## Build a Windows executable

Install PyInstaller and build from the project directory:

```bash
pip install pyinstaller
pyinstaller --clean StudyPlanner.spec
```

If you use a custom PyInstaller spec, include the `gui`, `utils` and `study_goals.py` modules. The database is stored next to the executable, so copy `study_planner.db` with the executable when moving the app to another computer.

## Backup

Close the app and copy `study_planner.db` to a safe location. To restore, place the backup next to `main.py` (or next to the executable) while the app is closed.
