from app import create_app, db
from app.models import User
import unittest

class AdminFlowTest(unittest.TestCase):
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

    def test_admin_access(self):
        print("\nVerifying Admin Access...")
        # Check if admin exists from init_db.py
        admin = User.query.filter_by(role='admin').first()
        if not admin:
            print("Admin not found. Creating one...")
            admin = User(username='admin', email='admin@nexusflow.dev', role='admin')
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
        
        # Try login
        response = self.client.post('/auth/login', data={
            'email': 'admin@nexusflow.dev',
            'password': 'admin123'
        }, follow_redirects=True)
        print(f"Login Status: {response.status_code}")
        
        # Access admin dashboard
        response = self.client.get('/admin/dashboard')
        print(f"Admin Dashboard Status: {response.status_code}")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Admin Dashboard', response.data)
        print("Admin access verified.")

if __name__ == '__main__':
    unittest.main()
