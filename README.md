# TaskFlow – Project Management Tool

A beginner-friendly full-stack project inspired by Trello/Asana, built with Python Flask, SQLite, HTML, CSS and JavaScript.

## Features
- User registration and login (passwords are hashed)
- Create group projects
- Invite registered users to projects using their email
- Create tasks, assign teammates and set due dates
- Move tasks between To Do, In Progress and Completed
- Task comments and discussion
- Notifications for project invitations, task assignments, status changes and comments
- Notification count refreshes automatically every 5 seconds (polling)

## Requirements
- Python 3.9 or newer
- Internet connection only for loading the Google Fonts used by the design (the app itself works without it)

## Run on Windows
1. Extract the ZIP file.
2. Open the extracted `project_management_tool` folder.
3. Click the address bar in File Explorer, type `cmd`, and press Enter.
4. Create a virtual environment (recommended):
   ```bash
   python -m venv venv
   venv\\Scripts\\activate
   ```
5. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
6. Start the website:
   ```bash
   python app.py
   ```
7. Open this address in Chrome:
   `http://127.0.0.1:5000`

## Quick test
1. Register User A with one email.
2. Register User B using another email (use a second browser/incognito window to test two accounts).
3. Login as User A and create a project.
4. Add User B using their registered email in Team Members.
5. Create a task and assign it to User B.
6. Login as User B and check Notifications, open the project and add a comment or change task status.

## Database
The SQLite database `project_manager.db` is automatically created in the project folder the first time the app starts.

## Notes
- This is an educational internship task project, not a production deployment. Before public deployment, configure a strong `SECRET_KEY`, add CSRF protection, rate limiting, stronger authorization tests and production server settings.
- Notifications use periodic HTTP polling, not WebSockets. The task's optional WebSocket enhancement can be added as a separate upgrade.
