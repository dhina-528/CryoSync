from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import Event, Registration, EVENT_CATEGORIES
from app.email import send_email
from datetime import datetime
import os, secrets
from PIL import Image
from flask import current_app
from app.models import Notification

bp = Blueprint('main', __name__)

@bp.route('/')
def index():
    return render_template('index.html')

@bp.context_processor
def inject_notifications():
    if current_user.is_authenticated:
        notifications = current_user.notifications.filter_by(read=False).order_by(Notification.timestamp.desc()).all()
        return dict(notifications=notifications)
    return dict(notifications=[])

def save_picture(form_picture):
    random_hex = secrets.token_hex(8)
    _, f_ext = os.path.splitext(form_picture.filename)
    picture_fn = random_hex + f_ext
    picture_path = os.path.join(current_app.root_path, 'static/profile_pics', picture_fn)

    # Resize image
    output_size = (150, 150)
    i = Image.open(form_picture)
    i.thumbnail(output_size)
    i.save(picture_path)

    return picture_fn

@bp.route('/api/search_suggestions')
def search_suggestions():
    """API endpoint for search autocomplete."""
    q = request.args.get('q', '').strip()
    if len(q) < 2:
        return jsonify([])
    events = Event.query.filter(Event.title.ilike(f'%{q}%')).limit(5).all()
    return jsonify([{'id': e.id, 'title': e.title, 'date': e.date.strftime('%b %d, %Y')} for e in events])

@bp.route('/api/chat', methods=['POST'])
def chat():
    """Simple rule-based chatbot for demo purposes."""
    data = request.get_json()
    message = data.get('message', '').lower()
    
    response = "I'm not sure about that. Try asking about 'events', 'register', or 'schedule'."
    
    if any(w in message for w in ['hello', 'hi', 'hey']):
        response = "Hello! How can I help you today?"
    elif 'event' in message:
        # Fetch upcoming events
        events = Event.query.filter(Event.date >= datetime.utcnow()).order_by(Event.date.asc()).limit(3).all()
        if events:
            event_list = ", ".join([f"{e.title} on {e.date.strftime('%b %d')}" for e in events])
            response = f"Here are some upcoming events: {event_list}. Would you like to know more about any of them?"
        else:
            response = "There are no upcoming events at the moment."
    elif 'register' in message:
        response = "To register for an event, go to the Dashboard, find an event you like, and click 'Register'. You need to be logged in as a student."
    elif 'create' in message or 'organize' in message:
        response = "If you are an Organizer, you can create events from your Profile or Dashboard. If you're a student, you can switch roles in your Profile."
    elif 'time' in message or 'schedule' in message:
         response = "You can check the date and time of all events on the Dashboard. We sort them by date for you!"

    return jsonify({'response': response})

@bp.route('/dashboard')
def dashboard():
    query = Event.query.filter(Event.date >= datetime.utcnow())
    
    # Search
    search = request.args.get('search', '').strip()
    if search:
        query = query.filter(Event.title.ilike(f'%{search}%'))
    
    # Filter by category
    category = request.args.get('category', '').strip()
    if category:
        query = query.filter(Event.category == category)
    
    # Filter by venue
    venue = request.args.get('venue', '').strip()
    if venue:
        query = query.filter(Event.venue.ilike(f'%{venue}%'))
    
    # Date range filter
    date_from = request.args.get('date_from', '').strip()
    date_to = request.args.get('date_to', '').strip()
    if date_from:
        try:
            query = query.filter(Event.date >= datetime.strptime(date_from, '%Y-%m-%d'))
        except ValueError:
            pass
    if date_to:
        try:
            query = query.filter(Event.date <= datetime.strptime(date_to, '%Y-%m-%d'))
        except ValueError:
            pass
    
    # Sort
    sort = request.args.get('sort', 'date').strip()
    if sort == 'newest':
        query = query.order_by(Event.created_at.desc())
    elif sort == 'popular':
        # Sort by registration count (subquery)
        from sqlalchemy import func
        reg_count = db.session.query(
            Registration.event_id, func.count(Registration.id).label('cnt')
        ).filter(Registration.status == 'registered').group_by(Registration.event_id).subquery()
        query = query.outerjoin(reg_count, Event.id == reg_count.c.event_id).order_by(
            reg_count.c.cnt.desc())
    elif sort == 'name':
        query = query.order_by(Event.title.asc())
    else:
        query = query.order_by(Event.date.asc())
    
    events = query.all()
    
    user_registrations = []
    recommended_events = []
    if current_user.is_authenticated:
        user_registrations = [r.event_id for r in current_user.registrations.filter_by(status='registered')]
        if current_user.interests:
            interests_list = current_user.interests.split(',')
            recommended_events = Event.query.filter(Event.category.in_(interests_list), Event.date >= datetime.utcnow()).order_by(Event.date).limit(4).all()
    
    # Get unique venues for filter dropdown
    venues = db.session.query(Event.venue).distinct().order_by(Event.venue).all()
    venues = [v[0] for v in venues]
    
    return render_template('dashboard.html', events=events, user_registrations=user_registrations,
                           recommended_events=recommended_events,
                           categories=EVENT_CATEGORIES, venues=venues,
                           search=search, selected_category=category, selected_venue=venue,
                           date_from=date_from, date_to=date_to, selected_sort=sort)

@bp.route('/register/<int:event_id>', methods=['POST'])
@login_required
def register_event(event_id):
    if current_user.role == 'organizer':
        flash('Organizers cannot register for events.', 'warning')
        return redirect(url_for('main.dashboard'))
    
    event = Event.query.get_or_404(event_id)
    
    existing_reg = Registration.query.filter_by(user_id=current_user.id, event_id=event_id).first()
    if existing_reg:
        if existing_reg.status == 'cancelled':
            if event.is_full:
                 # Re-join as waitlist
                 existing_reg.status = 'waitlisted'
                 db.session.commit()
                 flash(f'Event is full. You are now on the waitlist.', 'warning')
                 send_email(f"Waitlist Joined: {event.title}", [current_user.email],
                   f"You have been added to the waitlist for {event.title}. We will notify you if a spot opens up.")
            else:
                 # Re-register
                 existing_reg.status = 'registered'
                 existing_reg.timestamp = datetime.utcnow()
                 db.session.commit()
                 send_email(f"Registration Confirmed: {event.title}", [current_user.email], 
                           f"You have successfully re-registered for {event.title} at {event.venue} on {event.date}.")
                 flash(f'Successfully re-registered for {event.title}!', 'success')
        elif existing_reg.status == 'waitlisted':
             flash('You are already on the waitlist.', 'warning')
        else:
            flash('You are already registered for this event.', 'info')
        return redirect(url_for('main.dashboard'))

    # Check capacity & Waitlist logic for new registrations
    if event.is_full:
        # Offer waitlist
        reg = Registration(user_id=current_user.id, event_id=event_id, status='waitlisted')
        db.session.add(reg)
        db.session.commit()
        send_email(f"Waitlist Joined: {event.title}", [current_user.email],
                   f"You have been added to the waitlist for {event.title}. We will notify you if a spot opens up.")
        flash(f'Capacity full. You have been added to the waitlist for "{event.title}".', 'warning')
        return redirect(url_for('main.dashboard'))

    reg = Registration(user_id=current_user.id, event_id=event_id, status='registered')
    db.session.add(reg)
    db.session.commit()
    send_email(f"Registration Confirmed: {event.title}", [current_user.email], 
               f"You have successfully registered for {event.title} at {event.venue} on {event.date}.")
    flash(f'Successfully registered for {event.title}!', 'success')
    return redirect(url_for('main.dashboard'))

@bp.route('/cancel_registration/<int:event_id>', methods=['POST'])
@login_required
def cancel_registration(event_id):
    reg = Registration.query.filter(
        Registration.user_id == current_user.id,
        Registration.event_id == event_id,
        Registration.status.in_(['registered', 'waitlisted'])
    ).first()
    if reg:
        event = Event.query.get(event_id)
        # Verify status was registered before cancelling (to avoid cancelling a waitlist item generally, though acts same)
        was_registered = reg.status == 'registered'
        reg.status = 'cancelled'
        db.session.commit()
        
        send_email(f"Cancellation Confirmed: {event.title}", [current_user.email], 
                   f"You have successfully cancelled your registration for {event.title}.")
        flash('Registration cancelled successfully.', 'info')

        # Auto-promote waitlist
        if was_registered and not event.is_full:
            waitlisted = Registration.query.filter_by(event_id=event_id, status='waitlisted').order_by(Registration.timestamp.asc()).first()
            if waitlisted:
                waitlisted.status = 'registered'
                # Notify promoted user
                user_promoted = waitlisted.student
                send_email(f"You're in! {event.title}", [user_promoted.email],
                           f"Good news! A spot opened up for {event.title} and you have been automatically registered.")
                # Add in-app notification
                note = Notification(user_id=user_promoted.id, message=f"You've been promoted from waitlist for {event.title}!", type='success')
                db.session.add(note)
                db.session.commit()
    else:
        flash('No active registration found.', 'warning')
    return redirect(url_for('main.my_registrations'))

@bp.route('/my_registrations')
@login_required
def my_registrations():
    registrations = Registration.query.filter_by(user_id=current_user.id).order_by(Registration.timestamp.desc()).all()
    return render_template('my_registrations.html', registrations=registrations)

@bp.route('/switch_role', methods=['POST'])
@login_required
def switch_role():
    if current_user.is_admin:
        flash('Admin role cannot be switched.', 'warning')
        return redirect(url_for('main.profile'))
    if current_user.role == 'student':
        current_user.role = 'organizer'
        db.session.commit()
        flash('🎉 You are now an Event Manager! You can create and manage events.', 'success')
    else:
        current_user.role = 'student'
        db.session.commit()
        flash('🎓 You are now a Student! You can browse and register for events.', 'success')
    return redirect(url_for('main.profile'))

@bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    from app.forms import ProfileForm
    form = ProfileForm()

    if current_user.role == 'organizer':
        activities = Event.query.filter_by(organizer_id=current_user.id).order_by(Event.created_at.desc()).limit(10).all()
    else:
        activities = Registration.query.filter_by(user_id=current_user.id).order_by(Registration.timestamp.desc()).limit(10).all()

    if form.validate_on_submit():
        # Check if username changed and is taken
        if form.username.data != current_user.username:
            from app.models import User
            existing = User.query.filter_by(username=form.username.data).first()
            if existing:
                flash('That username is already taken.', 'danger')
                return render_template('profile.html', form=form, activities=activities)
        if form.avatar.data:
            picture_file = save_picture(form.avatar.data)
            current_user.avatar_file = picture_file
        
        current_user.username = form.username.data
        current_user.bio = form.bio.data
        # Join interests list to string
        current_user.interests = ','.join(form.interests.data) if form.interests.data else ''
        
        db.session.commit()
        flash('Profile updated!', 'success')
        return redirect(url_for('main.profile'))
    elif request.method == 'GET':
        form.username.data = current_user.username
        form.bio.data = current_user.bio
        form.interests.data = current_user.interests.split(',') if current_user.interests else []
    
    return render_template('profile.html', form=form, activities=activities)
