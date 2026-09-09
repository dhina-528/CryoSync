from app import create_app, db
from app.models import User, Event
from datetime import datetime, timedelta

app = create_app()
with app.app_context():
    admin = User.query.filter_by(role='admin').first()
    if not admin:
        print("Admin not found. Run init_db.py first.")
        exit(1)
    
    # Check if events already exist
    if Event.query.count() > 0:
        print("Events already exist. Skipping seeding.")
    else:
        events = [
            Event(
                title="Google Tech Talk",
                description="Join us for a deep dive into the latest AI innovations from Google.",
                date=datetime.utcnow() + timedelta(days=5),
                venue="Main Auditorium",
                category="tech",
                capacity=100,
                organizer=admin
            ),
            Event(
                title="Campus Music Fest",
                description="Night of music and dance featuring local campus bands.",
                date=datetime.utcnow() + timedelta(days=10),
                venue="Open Stage",
                category="cultural",
                capacity=500,
                organizer=admin
            ),
             Event(
                title="Web Dev Workshop",
                description="Learn the basics of Flask and modern web development.",
                date=datetime.utcnow() + timedelta(days=2),
                venue="Lab 4, Tech Block",
                category="workshop",
                capacity=30,
                organizer=admin
            )
        ]
        db.session.add_all(events)
        db.session.commit()
        print("Successfully seeded 3 sample events.")
