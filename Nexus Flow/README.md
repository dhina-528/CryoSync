# Nexus Flow – Event Management

A centralized digital solution to simplify the end-to-end event lifecycle for campus events.

## Features
- **Organizer**: Create, edit, and manage events.
- **Student**: View upcoming events, register, and track registrations.
- **System**: Secure login/registration, role-based access control.

## Setup

1.  **Create Virtual Environment**:
    ```bash
    python -m venv venv
    venv\Scripts\activate
    ```

2.  **Install Dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

3.  **Initialize Database**:
    ```bash
    python init_db.py
    ```

4.  **Run Application**:
    ```bash
    python run.py
    ```

## Testing
Run the integration tests:
```bash
python -m unittest tests/test_flow.py
```

## Tech Stack
- Frontend: HTML5, CSS3, Bootstrap 5
- Backend: Flask, Python
- Database: SQLite (SQLAlchemy)
