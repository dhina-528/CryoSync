from flask import render_template, current_app
from flask_mail import Message
from app import mail
from threading import Thread

def send_async_email(app, msg):
    with app.app_context():
        try:
            mail.send(msg)
        except Exception as e:
            print(f"Failed to send email: {e}")

def send_email(subject, recipients, text_body, html_body=None, bcc=None):
    if isinstance(recipients, str):
        recipients = [recipients]
    
    msg = Message(subject, recipients=recipients, bcc=bcc)
    msg.body = text_body
    if html_body:
        msg.html = html_body
        
    Thread(target=send_async_email, args=(current_app._get_current_object(), msg)).start()
