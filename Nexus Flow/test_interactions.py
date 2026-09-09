from app import create_app, db
from app.models import User
import unittest

class InteractionTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.app.config['WTF_CSRF_ENABLED'] = False
        self.app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        self.client = self.app.test_client()
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def test_registration_flow(self):
        print("\nTesting Registration Flow...")
        response = self.client.post('/auth/register', data={
            'username': 'testuser',
            'email': 'testuser@example.com',
            'password': 'password123',
            'confirm_password': 'password123',
            'role': 'student'
        }, follow_redirects=True)
        print(f"Status Code: {response.status_code}")
        # Check for success message or redirect to login
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Your account has been created', response.data)
        
        user = User.query.filter_by(username='testuser').first()
        self.assertIsNotNone(user)
        print("Registration Successful.")

    def test_login_flow(self):
        print("\nTesting Login Flow...")
        # Create user first
        user = User(username='loginuser', email='loginuser@example.com', role='student')
        user.set_password('password123')
        db.session.add(user)
        db.session.commit()

        response = self.client.post('/auth/login', data={
            'email': 'loginuser@example.com',
            'password': 'password123'
        }, follow_redirects=True)
        print(f"Status Code: {response.status_code}")
        self.assertEqual(response.status_code, 200)
        # Check if "Logout" appears, meaning login worked
        self.assertIn(b'Logout', response.data)
        print("Login Successful.")

if __name__ == '__main__':
    unittest.main()
