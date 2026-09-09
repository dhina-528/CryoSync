from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app import db, login_manager
import uuid

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), index=True, unique=True, nullable=False)
    email = db.Column(db.String(120), index=True, unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    role = db.Column(db.String(20), nullable=False, default='student')
    bio = db.Column(db.Text, default='')
    avatar_file = db.Column(db.String(20), nullable=False, default='default_avatar.png')
    interests = db.Column(db.String(200), default='') # Comma-separated list
    
    # Relationships
    events_created = db.relationship('Event', backref='organizer', lazy='dynamic')
    registrations = db.relationship('Registration', backref='student', lazy='dynamic')
    comments = db.relationship('Comment', backref='author', lazy='dynamic')

    reviews = db.relationship('Review', backref='reviewer', lazy='dynamic')
    notifications = db.relationship('Notification', backref='recipient', lazy='dynamic')

    @property
    def is_admin(self):
        return self.role == 'admin'

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f'<User {self.username}>'

EVENT_CATEGORIES = [
    ('tech', 'Tech'),
    ('sports', 'Sports'),
    ('cultural', 'Cultural'),
    ('workshop', 'Workshop'),
    ('seminar', 'Seminar'),
    ('other', 'Other')
]

class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    date = db.Column(db.DateTime, nullable=False, index=True)
    venue = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(30), nullable=False, default='other')
    capacity = db.Column(db.Integer, nullable=True, default=None)
    image_filename = db.Column(db.String(200), nullable=True, default=None)
    created_at = db.Column(db.DateTime, index=True, default=datetime.utcnow)
    organizer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    # Relationships
    registrations = db.relationship('Registration', backref='event', lazy='dynamic')
    comments = db.relationship('Comment', backref='event', lazy='dynamic', order_by='Comment.timestamp.desc()')
    reviews = db.relationship('Review', backref='event', lazy='dynamic')

    @property
    def registered_count(self):
        return Registration.query.filter_by(event_id=self.id, status='registered').count()

    @property
    def is_full(self):
        if self.capacity is None:
            return False
        return self.registered_count >= self.capacity

    @property
    def spots_left(self):
        if self.capacity is None:
            return None
        return max(0, self.capacity - self.registered_count)

    @property
    def avg_rating(self):
        reviews = Review.query.filter_by(event_id=self.id).all()
        if not reviews:
            return None
        return round(sum(r.rating for r in reviews) / len(reviews), 1) # type: ignore

    @property
    def review_count(self):
        return Review.query.filter_by(event_id=self.id).count()

    def __repr__(self):
        return f'<Event {self.title}>'

class Registration(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey('event.id'), nullable=False)
    status = db.Column(db.String(20), default='registered') # registered, waitlisted, cancelled
    qr_token = db.Column(db.String(64), unique=True, default=lambda: uuid.uuid4().hex)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Registration User:{self.user_id} Event:{self.event_id}>'

class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey('event.id'), nullable=False)

    def __repr__(self):
        return f'<Comment {self.id} by User:{self.user_id}>'

class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    rating = db.Column(db.Integer, nullable=False)  # 1-5 stars
    text = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey('event.id'), nullable=False)
    
    # Ensure one review per user per event
    __table_args__ = (db.UniqueConstraint('user_id', 'event_id', name='unique_user_event_review'),)

    def __repr__(self):
        return f'<Review {self.rating}★ by User:{self.user_id}>'

class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    message = db.Column(db.String(255), nullable=False)
    type = db.Column(db.String(50), default='info') # info, success, warning, error
    timestamp = db.Column(db.DateTime, index=True, default=datetime.utcnow)
    read = db.Column(db.Boolean, default=False)
    
    def __repr__(self):
        return f'<Notification {self.id} User:{self.user_id}>'


