from app import create_app, db
from app.models import User, Event, Registration
import os

app = create_app()
with app.app_context():
    print(f"User count: {User.query.count()}")
    print(f"Event count: {Event.query.count()}")
    print(f"Registration count: {Registration.query.count()}")
    
    # Check for admin
    admin = User.query.filter_by(role='admin').first()
    print(f"Admin exists: {admin is not None}")
    if admin:
        print(f"Admin username: {admin.username}")

print("\nChecking Template Directories...")
templates_dir = os.path.join('app', 'templates')
blueprint_dirs = ['auth', 'events', 'admin', 'errors']
print(f"Base templates exists: {os.path.exists(os.path.join(templates_dir, 'base.html'))}")
for d in blueprint_dirs:
    path = os.path.join(templates_dir, d)
    print(f"Directory {d} exists: {os.path.exists(path)}")
    if os.path.exists(path):
        print(f"  Files: {os.listdir(path)}")

print("\nChecking Static Files...")
static_dir = os.path.join('app', 'static')
print(f"style.css exists: {os.path.exists(os.path.join(static_dir, 'style.css'))}")
