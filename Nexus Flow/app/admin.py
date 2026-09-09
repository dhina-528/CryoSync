from flask import Blueprint, render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user
from app import db
from app.models import User, Event, Registration, Comment, Review, Notification
from functools import wraps

bp = Blueprint('admin', __name__)


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            abort(403)
        return f(*args, **kwargs)
    return decorated_function


@bp.route('/')
@bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    stats = {
        'users': User.query.count(),
        'events': Event.query.count(),
        'registrations': Registration.query.filter_by(status='registered').count(),
        'comments': Comment.query.count(),
    }
    users = User.query.order_by(User.id.asc()).all()
    events = Event.query.order_by(Event.date.desc()).all()
    return render_template('admin/dashboard.html', stats=stats, users=users, events=events)


@bp.route('/change_role/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def change_role(user_id):
    user = User.query.get_or_404(user_id)
    new_role = request.form.get('role', 'student')
    if new_role not in ('student', 'organizer', 'admin'):
        flash('Invalid role.', 'danger')
        return redirect(url_for('admin.dashboard'))
    # Prevent removing the last admin
    if user.is_admin and new_role != 'admin':
        admin_count = User.query.filter_by(role='admin').count()
        if admin_count <= 1:
            flash('Cannot demote the last admin account.', 'danger')
            return redirect(url_for('admin.dashboard'))
    user.role = new_role
    db.session.commit()
    flash(f'Role for {user.username} changed to {new_role}.', 'success')
    return redirect(url_for('admin.dashboard'))


@bp.route('/delete_user/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.is_admin:
        flash('Admin accounts cannot be deleted.', 'danger')
        return redirect(url_for('admin.dashboard'))
    # Cascade delete: remove registrations, comments, reviews, notifications
    Registration.query.filter_by(user_id=user.id).delete()
    Comment.query.filter_by(user_id=user.id).delete()
    Review.query.filter_by(user_id=user.id).delete()
    Notification.query.filter_by(user_id=user.id).delete()
    # Delete events created by this user
    for event in Event.query.filter_by(organizer_id=user.id).all():
        Registration.query.filter_by(event_id=event.id).delete()
        Comment.query.filter_by(event_id=event.id).delete()
        Review.query.filter_by(event_id=event.id).delete()
        db.session.delete(event)
    db.session.delete(user)
    db.session.commit()
    flash(f'User {user.username} deleted.', 'info')
    return redirect(url_for('admin.dashboard'))


@bp.route('/delete_event/<int:event_id>', methods=['POST'])
@login_required
@admin_required
def delete_event(event_id):
    event = Event.query.get_or_404(event_id)
    Registration.query.filter_by(event_id=event.id).delete()
    Comment.query.filter_by(event_id=event.id).delete()
    Review.query.filter_by(event_id=event.id).delete()
    db.session.delete(event)
    db.session.commit()
    flash(f'Event "{event.title}" deleted.', 'info')
    return redirect(url_for('admin.dashboard'))
