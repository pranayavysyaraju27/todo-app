# Zenith — Premium Flask Todo & Productivity App

A polished SaaS-style productivity platform built with **Flask + SQLAlchemy + Bootstrap 5**.

## Features
- Task CRUD with priority, category, due date/time, important flag, recurring (daily/weekly/monthly)
- Subtasks, notes/description
- Drag-and-drop reordering (SortableJS)
- Animated checkboxes, confetti when all done, toast notifications, sound chime
- Filters: Today / Upcoming / Important / Pending / Completed + instant search
- Dashboard with progress ring, streak tracking, motivational quotes, real-time clock
- Calendar view (FullCalendar)
- Productivity analytics (Chart.js — last 7 days + priority breakdown)
- Pomodoro timer in the sidebar
- Dark / light mode + 5 accent color themes
- Voice input for adding tasks (Web Speech API)
- Browser notifications
- Keyboard shortcuts: `N` new task · `/` search · `T` theme · `P` pomodoro
- Glassmorphism UI, gradient animated background orbs, smooth transitions
- Fully mobile responsive with collapsible sidebar
- Floating quick-add FAB

## Run

```bash
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000

The SQLite database is auto-created at `instance/database.db`.

## Project structure

```
todo_app/
├── app.py
├── requirements.txt
├── README.md
├── templates/
│   ├── base.html
│   ├── dashboard.html
│   ├── tasks.html
│   ├── calendar.html
│   ├── analytics.html
│   ├── settings.html
│   └── _task_item.html
├── static/
│   ├── css/style.css
│   ├── js/script.js
│   └── images/
└── instance/   (SQLite db lives here)
```

## Switch to MySQL (optional)
Set the URI in `app.py`:
```python
app.config["SQLALCHEMY_DATABASE_URI"] = "mysql+pymysql://user:pass@localhost/zenith"
```
and `pip install pymysql`.
