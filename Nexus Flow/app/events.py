from flask import Blueprint, render_template, redirect, url_for, flash, request, abort, send_from_directory, current_app, send_file, Response, jsonify
from flask_login import current_user, login_required
from app import db
from app.models import Event, Registration, Comment, Review
from app.forms import EventForm, CommentForm, ReviewForm, EmailAttendeesForm
from app.email import send_email
from datetime import datetime, timedelta
from werkzeug.utils import secure_filename # type: ignore
from sqlalchemy import func

import os, uuid, io, json

bp = Blueprint('events', __name__)

def save_image(form_image):
    """Save uploaded image with a unique filename and return the filename."""
    ext = os.path.splitext(form_image.filename)[1].lower()
    unique_name = uuid.uuid4().hex + ext
    upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], unique_name)
    form_image.save(upload_path)
    return unique_name

@bp.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(current_app.config['UPLOAD_FOLDER'], filename)

# ---- QR Code Ticket ----

@bp.route('/ticket/<int:reg_id>')
@login_required
def ticket(reg_id):
    reg = Registration.query.get_or_404(reg_id)
    if reg.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    return render_template('events/ticket.html', registration=reg)

@bp.route('/ticket/qr/<token>')
def ticket_qr(token):
    """Generate QR code image for a ticket token."""
    import qrcode # type: ignore
    reg = Registration.query.filter_by(qr_token=token).first_or_404()
    checkin_url = url_for('events.checkin', token=token, _external=True)
    
    qr = qrcode.QRCode(version=1, box_size=10, border=3)
    qr.add_data(checkin_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#6366f1", back_color="white")
    
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return send_file(buf, mimetype='image/png')

@bp.route('/checkin/<token>')
def checkin(token):
    """Check-in page when QR code is scanned."""
    reg = Registration.query.filter_by(qr_token=token).first_or_404()
    return render_template('events/checkin.html', registration=reg)

# ---- Calendar Integration ----

@bp.route('/event/<int:event_id>/calendar.ics')
def download_ics(event_id):
    """Generate and download .ics calendar file for an event."""
    from icalendar import Calendar, Event as CalEvent # type: ignore
    event = Event.query.get_or_404(event_id)
    
    cal = Calendar()
    cal.add('prodid', '-//Nexus Flow//EN')
    cal.add('version', '2.0')
    
    cal_event = CalEvent()
    cal_event.add('summary', event.title)
    cal_event.add('description', event.description or '')
    cal_event.add('dtstart', event.date)
    cal_event.add('dtend', event.date + timedelta(hours=2))
    cal_event.add('location', event.venue)
    cal_event.add('uid', f'event-{event.id}@nexusflow')
    
    cal.add_component(cal_event)
    
    response = Response(cal.to_ical(), mimetype='text/calendar')
    response.headers['Content-Disposition'] = f'attachment; filename="{event.title}.ics"'
    return response

@bp.route('/event/<int:event_id>/gcal')
def google_calendar(event_id):
    """Redirect to Google Calendar with pre-filled event details."""
    event = Event.query.get_or_404(event_id)
    start = event.date.strftime('%Y%m%dT%H%M%S')
    end = (event.date + timedelta(hours=2)).strftime('%Y%m%dT%H%M%S')
    
    gcal_url = (
        f"https://www.google.com/calendar/render?action=TEMPLATE"
        f"&text={event.title}"
        f"&dates={start}/{end}"
        f"&details={event.description or ''}"
        f"&location={event.venue}"
    )
    return redirect(gcal_url)

# ---- Event CRUD ----

@bp.route('/create_event', methods=['GET', 'POST'])
@login_required
def create_event():
    if current_user.role != 'organizer' and not current_user.is_admin:
        abort(403)
    form = EventForm()
    if form.validate_on_submit():
        image_file = None
        if form.image.data and form.image.data.filename:
            image_file = save_image(form.image.data)
        event = Event(title=form.title.data,
                      description=form.description.data,
                      date=form.date.data,
                      venue=form.venue.data,
                      category=form.category.data,
                      capacity=form.capacity.data if form.capacity.data else None,
                      image_filename=image_file,
                      organizer=current_user)
        db.session.add(event)
        db.session.commit()
        flash('Event has been created!', 'success')
        return redirect(url_for('events.my_events'))
    return render_template('events/create_event.html', title='Create Event', form=form)

@bp.route('/my_events')
@login_required
def my_events():
    if current_user.role != 'organizer' and not current_user.is_admin:
        abort(403)
    events = Event.query.filter_by(organizer=current_user).order_by(Event.date.desc()).all()
    return render_template('events/my_events.html', events=events)

@bp.route('/event/<int:event_id>', methods=['GET', 'POST'])
def event_detail(event_id):
    event = Event.query.get_or_404(event_id)
    is_registered = False
    user_registration = None
    if current_user.is_authenticated and current_user.role == 'student':
        reg = Registration.query.filter_by(
            user_id=current_user.id, event_id=event_id, status='registered').first()
        is_registered = reg is not None
        user_registration = reg
    
    # Comments
    comment_form = CommentForm()
    if comment_form.validate_on_submit() and current_user.is_authenticated:
        comment = Comment(text=comment_form.text.data, user_id=current_user.id, event_id=event_id)
        db.session.add(comment)
        db.session.commit()
        flash('Comment posted!', 'success')
        return redirect(url_for('events.event_detail', event_id=event_id))
    
    # Reviews
    review_form = ReviewForm()
    existing_review = None
    if current_user.is_authenticated:
        existing_review = Review.query.filter_by(user_id=current_user.id, event_id=event_id).first()
    
    comments = Comment.query.filter_by(event_id=event_id).order_by(Comment.timestamp.desc()).all()
    reviews = Review.query.filter_by(event_id=event_id).order_by(Review.timestamp.desc()).all()
    
    return render_template('events/event_detail.html', event=event, is_registered=is_registered,
                           user_registration=user_registration,
                           comment_form=comment_form, comments=comments,
                           review_form=review_form, reviews=reviews, existing_review=existing_review)

@bp.route('/event/<int:event_id>/review', methods=['POST'])
@login_required
def post_review(event_id):
    event = Event.query.get_or_404(event_id)
    form = ReviewForm()
    if form.validate_on_submit():
        existing = Review.query.filter_by(user_id=current_user.id, event_id=event_id).first()
        if existing:
            existing.rating = int(form.rating.data)
            existing.text = form.text.data
            existing.timestamp = datetime.utcnow()
            flash('Review updated!', 'success')
        else:
            review = Review(rating=int(form.rating.data), text=form.text.data,
                          user_id=current_user.id, event_id=event_id)
            db.session.add(review)
            flash('Review posted!', 'success')
        db.session.commit()
    return redirect(url_for('events.event_detail', event_id=event_id))

@bp.route('/edit_event/<int:event_id>', methods=['GET', 'POST'])
@login_required
def edit_event(event_id):
    event = Event.query.get_or_404(event_id)
    if event.organizer != current_user and not current_user.is_admin:
        abort(403)
    form = EventForm()
    if form.validate_on_submit():
        event.title = form.title.data
        event.description = form.description.data
        event.date = form.date.data
        event.venue = form.venue.data
        event.category = form.category.data
        event.capacity = form.capacity.data if form.capacity.data else None
        if form.image.data and form.image.data.filename:
            event.image_filename = save_image(form.image.data)
        db.session.commit()
        flash('Event has been updated!', 'success')
        return redirect(url_for('events.event_detail', event_id=event.id))
    elif request.method == 'GET':
        form.title.data = event.title
        form.description.data = event.description
        form.date.data = event.date
        form.venue.data = event.venue
        form.category.data = event.category
        form.capacity.data = event.capacity
    form.submit.label.text = 'Update Event'
    return render_template('events/create_event.html', title='Edit Event', form=form, editing=True)

@bp.route('/event/<int:event_id>/email', methods=['GET', 'POST'])
@login_required
def email_attendees(event_id):
    event = Event.query.get_or_404(event_id)
    if event.organizer != current_user and not current_user.is_admin:
        abort(403)
    
    form = EmailAttendeesForm()
    if form.validate_on_submit():
        registrations = Registration.query.filter_by(event_id=event_id, status='registered').all()
        emails = [reg.student.email for reg in registrations]
        
        if emails:
            # Send to organizer, BCC attendees to protect privacy
            send_email(form.subject.data, [current_user.email], form.message.data, bcc=emails)
            flash(f'Email sent to {len(emails)} attendees.', 'success')
        else:
            flash('No registered attendees to email.', 'warning')
        return redirect(url_for('events.event_detail', event_id=event_id))
        
    return render_template('events/email_attendees.html', title='Email Attendees', form=form, event=event)

@bp.route('/delete_event/<int:event_id>', methods=['POST'])
@login_required
def delete_event(event_id):
    event = Event.query.get_or_404(event_id)
    if event.organizer != current_user and not current_user.is_admin:
        abort(403)
    Review.query.filter_by(event_id=event_id).delete()
    Comment.query.filter_by(event_id=event_id).delete()
    Registration.query.filter_by(event_id=event_id).delete()
    db.session.delete(event)
    db.session.commit()
    flash('Event has been deleted.', 'info')
    return redirect(url_for('events.my_events'))

    
@bp.route('/api/organizer/stats')
@login_required
def organizer_stats():
    if current_user.role != 'organizer':
        return jsonify({'error': 'Unauthorized'}), 403
        
    # 1. Registrations per event (Bar Chart)
    events = Event.query.filter_by(organizer=current_user).all()
    event_labels = [e.title for e in events]
    event_data = [e.registered_count for e in events]
    
    # 2. Registrations over time (Last 7 days) (Line Chart)
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=7)
    
    dates = [(start_date + timedelta(days=i)).strftime('%Y-%m-%d') for i in range(8)]
    daily_counts = {}
    for date_str in dates:
        daily_counts[date_str] = 0
    
    for event in events:
        regs = Registration.query.filter(
            Registration.event_id == event.id,
            Registration.timestamp >= start_date,
            Registration.status == 'registered'
        ).all()
        for r in regs:
            reg_date = r.timestamp.strftime('%Y-%m-%d')
            if reg_date in daily_counts:
                count = daily_counts.get(reg_date, 0)
                daily_counts[reg_date] = count + 1
                
    timeline_labels = list(daily_counts.keys())
    timeline_data = list(daily_counts.values())
    
    return jsonify({
        'event_labels': event_labels,
        'event_data': event_data,
        'timeline_labels': timeline_labels,
        'timeline_data': timeline_data
    })
