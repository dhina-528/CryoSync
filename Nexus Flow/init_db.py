from app import create_app, db
from app.models import User, Event, Registration, Comment, Review

app = create_app()

with app.app_context():
    db.create_all()
    
    # Create default admin user if none exists
    admin = User.query.filter_by(role='admin').first()
    if not admin:
        admin = User(username='admin', email='admin@nexusflow.dev', role='admin')
        admin.set_password('admin123')
        db.session.add(admin)
        db.session.commit()
        print("Admin user created: admin@nexusflow.dev / admin123")
    
    print("Database initialized!")
