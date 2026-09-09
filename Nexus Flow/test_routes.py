from app import create_app, db
from app.models import User, Event
import unittest

class FlaskTest(unittest.TestCase):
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

    def test_index(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)

    def test_dashboard(self):
        response = self.client.get('/dashboard')
        self.assertEqual(response.status_code, 200)

    def test_login_page(self):
        response = self.client.get('/auth/login')
        self.assertEqual(response.status_code, 200)

    def test_register_page(self):
        response = self.client.get('/auth/register')
        self.assertEqual(response.status_code, 200)

    def test_chatbot_api(self):
        response = self.client.post('/api/chat', json={'message': 'hello'})
        self.assertEqual(response.status_code, 200)
        self.assertIn('response', response.get_json())

    def test_admin_dashboard_with_login(self):
        # Create an admin user with a unique username
        import uuid
        uname = f'admin_{uuid.uuid4().hex[:8]}'
        admin = User(username=uname, email=f'{uname}@example.com', role='admin')
        admin.set_password('password')
        db.session.add(admin)
        db.session.commit()

        # Login
        self.client.post('/auth/login', data={
            'email': f'{uname}@example.com',
            'password': 'password'
        }, follow_redirects=True)

        # Access admin dashboard
        response = self.client.get('/admin/dashboard')
        # If CSRF is missing, this should fail with a 500 or Jinja error
        self.assertEqual(response.status_code, 200)

if __name__ == '__main__':
    unittest.main()
