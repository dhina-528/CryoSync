import unittest
from app import create_app, db
from app.models import User, Event, Registration
from config import Config

class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite://'
    WTF_CSRF_ENABLED = False

class SystemTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestConfig)
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()

    def register(self, username, email, password, role):
        return self.client.post('/auth/register', data=dict(
            username=username,
            email=email,
            password=password,
            confirm_password=password,
            role=role
        ), follow_redirects=True)

    def login(self, email, password):
        return self.client.post('/auth/login', data=dict(
            email=email,
            password=password
        ), follow_redirects=True)

    def logout(self):
        return self.client.get('/auth/logout', follow_redirects=True)

    def test_full_flow(self):
        # 1. Register & Login Organizer
        self.register('org1', 'org1@test.com', 'password', 'organizer')
        resp = self.login('org1@test.com', 'password')
        self.assertEqual(resp.status_code, 200)

        # 2. Create Event with category and capacity
        resp = self.client.post('/events/create_event', data=dict(
            title='Hackathon',
            description='Coding event for all',
            date='2026-12-31',
            venue='Hall A',
            category='tech',
            capacity='50'
        ), follow_redirects=True)
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'Event has been created', resp.data)

        # Verify model fields
        event = Event.query.filter_by(title='Hackathon').first()
        self.assertIsNotNone(event)
        self.assertEqual(event.category, 'tech')
        self.assertEqual(event.capacity, 50)
        self.assertEqual(event.registered_count, 0)
        self.assertFalse(event.is_full)
        self.assertEqual(event.spots_left, 50)

        # 3. Create unlimited event
        resp = self.client.post('/events/create_event', data=dict(
            title='Open Talk',
            description='Unlimited event',
            date='2026-12-15',
            venue='Auditorium',
            category='seminar',
            capacity=''
        ), follow_redirects=True)
        self.assertEqual(resp.status_code, 200)
        open_event = Event.query.filter_by(title='Open Talk').first()
        self.assertIsNone(open_event.capacity)
        self.assertFalse(open_event.is_full)
        self.assertIsNone(open_event.spots_left)

        # 4. Logout, Register & Login Student
        self.logout()
        self.register('stu1', 'stu1@test.com', 'password', 'student')
        self.login('stu1@test.com', 'password')

        # 5. Dashboard - Search & Filter
        resp = self.client.get('/dashboard')
        self.assertEqual(resp.status_code, 200)

        resp = self.client.get('/dashboard?search=Hack')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'Hackathon', resp.data)

        resp = self.client.get('/dashboard?category=tech')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'Hackathon', resp.data)

        resp = self.client.get('/dashboard?search=nonexistent')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'No events found', resp.data)

        # 6. Register for Event
        resp = self.client.post(f'/register/{event.id}', follow_redirects=True)
        self.assertIn(b'Successfully registered', resp.data)

        # 7. My Registrations
        resp = self.client.get('/my_registrations')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'Hackathon', resp.data)

        # 8. Cancel Registration
        resp = self.client.post(f'/cancel_registration/{event.id}', follow_redirects=True)
        self.assertIn(b'Registration cancelled', resp.data)
        stu1 = User.query.filter_by(email='stu1@test.com').first()
        reg = Registration.query.filter_by(user_id=stu1.id, event_id=event.id).first()
        self.assertEqual(reg.status, 'cancelled')

        # 9. Re-register
        resp = self.client.post(f'/register/{event.id}', follow_redirects=True)
        self.assertIn(b're-registered', resp.data)

        # 10. Profile page
        resp = self.client.get('/profile')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'stu1', resp.data)

        # 11. Update profile
        resp = self.client.post('/profile', data=dict(
            username='stu1',
            bio='I love hackathons!'
        ), follow_redirects=True)
        self.assertIn(b'Profile updated', resp.data)
        user = User.query.filter_by(username='stu1').first()
        self.assertEqual(user.bio, 'I love hackathons!')

    def test_capacity_sold_out(self):
        # Create organizer and event with capacity 1
        self.register('org2', 'org2@test.com', 'password', 'organizer')
        self.login('org2@test.com', 'password')
        self.client.post('/events/create_event', data=dict(
            title='Small Event',
            description='Only 1 spot',
            date='2026-12-31',
            venue='Room 1',
            category='workshop',
            capacity='1'
        ), follow_redirects=True)
        self.logout()

        event = Event.query.filter_by(title='Small Event').first()

        # Student 1 registers
        self.register('stu_a', 'stua@test.com', 'password', 'student')
        self.login('stua@test.com', 'password')
        resp = self.client.post(f'/register/{event.id}', follow_redirects=True)
        self.assertIn(b'Successfully registered', resp.data)
        event = Event.query.get(event.id)
        self.assertTrue(event.is_full)
        self.logout()

        # Student 2 tries — should be waitlisted
        self.register('stu_b', 'stub@test.com', 'password', 'student')
        self.login('stub@test.com', 'password')
        resp = self.client.post(f'/register/{event.id}', follow_redirects=True)
        # Should be added to waitlist, not rejected outright
        self.assertIn(b'Capacity full', resp.data)
        self.assertIn(b'waitlist', resp.data)

if __name__ == '__main__':
    unittest.main()
