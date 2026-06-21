import unittest
import os
import json
import sqlite3
import app
import db

class CircularMarketplaceTestCase(unittest.TestCase):
    def setUp(self):
        # Configure app for testing
        app.app.config['TESTING'] = True
        app.app.config['RATELIMIT_ENABLED'] = False
        app.app.config['LIMITER_ENABLED'] = False
        app.limiter.enabled = False
        # Use a separate test database
        self.test_db_path = os.path.join(os.path.dirname(__file__), 'test_marketplace.db')
        db.DATABASE_PATH = self.test_db_path
        
        # Initialize schema
        self.init_test_db()
        
        # Test client
        self.client = app.app.test_client()

    def tearDown(self):
        # Remove test database
        if os.path.exists(self.test_db_path):
            try:
                os.remove(self.test_db_path)
            except OSError:
                pass

    def init_test_db(self):
        conn = sqlite3.connect(self.test_db_path)
        schema_path = os.path.join(os.path.dirname(__file__), 'schema.sql')
        with open(schema_path, 'r') as f:
            conn.executescript(f.read())
        conn.commit()
        conn.close()

    def register_user(self, username, email, password):
        return self.client.post('/api/auth/register', 
            data=json.dumps({
                'username': username,
                'email': email,
                'password': password
            }),
            content_type='application/json'
        )

    def login_user(self, identity, password):
        return self.client.post('/api/auth/login',
            data=json.dumps({
                'identity': identity,
                'password': password
            }),
            content_type='application/json'
        )

    def create_product(self, token, name, description, category, condition, price, p_type, image_url=""):
        headers = {'Authorization': f'Bearer {token}'}
        return self.client.post('/api/products',
            headers=headers,
            data=json.dumps({
                'name': name,
                'description': description,
                'category': category,
                'condition': condition,
                'price': price,
                'type': p_type,
                'image_url': image_url
            }),
            content_type='application/json'
        )

    def test_user_authentication(self):
        # 1. Successful registration
        res = self.register_user('eco_alice', 'alice@eco.org', 'password123')
        self.assertEqual(res.status_code, 201)
        self.assertIn('registered successfully', res.get_json()['message'])
        
        # 2. Duplicate registration (username)
        res = self.register_user('eco_alice', 'alice2@eco.org', 'password123')
        self.assertEqual(res.status_code, 409)
        
        # 3. Duplicate registration (email)
        res = self.register_user('eco_bob', 'alice@eco.org', 'password123')
        self.assertEqual(res.status_code, 409)
        
        # 4. Successful login
        res = self.login_user('eco_alice', 'password123')
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn('token', data)
        self.assertEqual(data['user']['username'], 'eco_alice')
        
        # 5. Invalid credentials login
        res = self.login_user('eco_alice', 'wrongpassword')
        self.assertEqual(res.status_code, 401)

    def test_product_crud_and_search(self):
        # Setup users
        self.register_user('alice', 'alice@test.com', 'password')
        login_res = self.login_user('alice', 'password')
        token = login_res.get_json()['token']
        
        # 1. Create a product
        res = self.create_product(token, "MacBook Pro M2", "Developer laptop 32GB RAM excellent condition", "Electronics", "Like New", 1500.0, "sale")
        self.assertEqual(res.status_code, 201)
        
        # Create second product
        self.create_product(token, "Bamboo Straws", "Set of 10 reusable eco bamboo straws", "Others", "New", 0.0, "donation")
        
        # 2. Query products (no filter)
        res = self.client.get('/api/products')
        self.assertEqual(res.status_code, 200)
        products_data = res.get_json()
        products = products_data['products']
        self.assertEqual(len(products), 2)
        
        # 3. Filter category
        res = self.client.get('/api/products?category=Electronics')
        products_data = res.get_json()
        products = products_data['products']
        self.assertEqual(len(products), 1)
        self.assertEqual(products[0]['name'], "MacBook Pro M2")
        
        # 4. Search text
        res = self.client.get('/api/products?q=straws')
        products_data = res.get_json()
        products = products_data['products']
        self.assertEqual(len(products), 1)
        self.assertEqual(products[0]['name'], "Bamboo Straws")

    def test_recommendation_system(self):
        # Register user
        self.register_user('bob', 'bob@test.com', 'password')
        token = self.login_user('bob', 'password').get_json()['token']
        
        # Create similar laptop listings
        self.create_product(token, "MacBook Pro M2", "Powerful developer laptop with M2 chip and 32GB RAM", "Electronics", "Like New", 1500.0, "sale")
        self.create_product(token, "ThinkPad X1 Carbon", "Business laptop with Intel i7 processor, 16GB RAM, lightweight", "Electronics", "Good", 800.0, "sale")
        self.create_product(token, "MacBook Air M1", "Lightweight student laptop with M1 chip and 8GB RAM", "Electronics", "Good", 600.0, "sale")
        self.create_product(token, "Gardening spade", "Iron gardening tool spade with wooden handle", "Others", "Good", 10.0, "sale")
        
        # Get products to find IDs
        products_data = self.client.get('/api/products').get_json()
        products = products_data['products']
        mbp_id = next(p['id'] for p in products if "MacBook Pro" in p['name'])
        
        # Fetch MacBook Pro details and check recommendations
        res = self.client.get(f'/api/products/{mbp_id}')
        self.assertEqual(res.status_code, 200)
        details = res.get_json()
        
        # Verify recommended products
        recs = details['recommendations']
        self.assertTrue(len(recs) > 0)
        
        # First recommendation should be MacBook Air M1 (sharing "laptop", "M1/M2 chip", etc)
        # or ThinkPad X1 Carbon. The Gardening spade should be last or excluded due to poor similarity.
        recommended_names = [r['name'] for r in recs]
        self.assertIn("MacBook Air M1", recommended_names)
        self.assertIn("ThinkPad X1 Carbon", recommended_names)
        
        # Verify that MacBook Air M1 is ranked higher than Gardening spade
        mb_air_idx = recommended_names.index("MacBook Air M1")
        if "Gardening spade" in recommended_names:
            spade_idx = recommended_names.index("Gardening spade")
            self.assertTrue(mb_air_idx < spade_idx, "MacBook Air should be more similar than gardening spade")

    def test_transaction_flows(self):
        # Setup Alice and Bob
        self.register_user('alice', 'alice@test.com', 'password')
        alice_token = self.login_user('alice', 'password').get_json()['token']
        
        self.register_user('bob', 'bob@test.com', 'password')
        bob_login = self.login_user('bob', 'password').get_json()
        bob_token = bob_login['token']
        bob_id = bob_login['user']['id']
        
        # Alice lists a book for sale and a table for donation
        p1_res = self.create_product(alice_token, "Calculus Textbook", "University calculus textbook 8th edition", "Books", "Good", 30.0, "sale")
        p1_id = p1_res.get_json()['product_id']
        
        p2_res = self.create_product(alice_token, "Wooden Coffee Table", "Slightly scratched coffee table solid pine wood", "Furniture", "Fair", 0.0, "donation")
        p2_id = p2_res.get_json()['product_id']
        
        # 1. Alice tries to buy her own listing (should fail)
        headers = {'Authorization': f'Bearer {alice_token}'}
        res = self.client.post(f'/api/products/{p1_id}/purchase', headers=headers)
        self.assertEqual(res.status_code, 400)
        self.assertIn('cannot buy or claim your own', res.get_json()['message'])
        
        # 2. Bob claims the donation (wooden table)
        headers = {'Authorization': f'Bearer {bob_token}'}
        res = self.client.post(f'/api/products/{p2_id}/purchase', headers=headers)
        self.assertEqual(res.status_code, 200)
        self.assertIn('successfully claimed', res.get_json()['message'])
        
        # 3. Verify product is no longer available in general marketplace list
        products_data = self.client.get('/api/products').get_json()
        products = products_data['products']
        active_ids = [p['id'] for p in products]
        self.assertNotIn(p2_id, active_ids)
        
        # 4. Check Bob's profile to see if transaction is logged
        profile_res = self.client.get('/api/users/profile', headers=headers)
        self.assertEqual(profile_res.status_code, 200)
        profile_data = profile_res.get_json()
        self.assertEqual(len(profile_data['purchases']), 1)
        self.assertEqual(profile_data['purchases'][0]['name'], "Wooden Coffee Table")

    def test_image_upload(self):
        # 1. Register and login
        self.register_user('uploader_user', 'up@test.com', 'password')
        token = self.login_user('uploader_user', 'password').get_json()['token']
        headers = {'Authorization': f'Bearer {token}'}
        
        # 2. Post a mock image file
        import io
        mock_file_data = (io.BytesIO(b"dummy image bytes"), "test_image.png")
        
        res = self.client.post('/api/upload',
            headers=headers,
            data={'image': mock_file_data},
            content_type='multipart/form-data'
        )
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn('/static/uploads/', data['image_url'])
        self.assertIn('uploaded successfully', data['message'])

        # 3. Test invalid extension
        mock_text_file = (io.BytesIO(b"plain text files"), "test_image.txt")
        res = self.client.post('/api/upload',
            headers=headers,
            data={'image': mock_text_file},
            content_type='multipart/form-data'
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn('File type not allowed', res.get_json()['message'])

    def test_eco_metrics_and_badges(self):
        # Setup users
        self.register_user('donor_user', 'donor@test.com', 'password')
        donor_token = self.login_user('donor_user', 'password').get_json()['token']
        
        self.register_user('claimer_user', 'claimer@test.com', 'password')
        claimer_token = self.login_user('claimer_user', 'password').get_json()['token']
        
        # 1. Donor lists items: 1 Electronics, 1 Books
        p1 = self.create_product(donor_token, "Laptop", "Electronics details", "Electronics", "Good", 0.0, "donation")
        p1_id = p1.get_json()['product_id']
        self.create_product(donor_token, "Novel", "Book details", "Books", "Good", 0.0, "donation")
        
        # Verify donor has listed items (Eco Pioneer badge should be earned)
        headers_donor = {'Authorization': f'Bearer {donor_token}'}
        profile_donor = self.client.get('/api/users/profile', headers=headers_donor).get_json()
        self.assertEqual(profile_donor['impact']['items_diverted'], 2)
        self.assertTrue(profile_donor['impact']['badges']['eco_pioneer']['earned'])
        self.assertFalse(profile_donor['impact']['badges']['green_donor']['earned']) # Not claimed yet

        # 2. Claimer claims Laptop (Electronics: 15kg CO2)
        headers_claimer = {'Authorization': f'Bearer {claimer_token}'}
        self.client.post(f'/api/products/{p1_id}/purchase', headers=headers_claimer)
        
        # 3. Check updated donor profile: Laptop claimed (Green Donor badge earned)
        profile_donor = self.client.get('/api/users/profile', headers=headers_donor).get_json()
        self.assertTrue(profile_donor['impact']['badges']['green_donor']['earned'])
        # Donor listings count = 2, donations_completed = 1.
        # CO2 saved from donations completed = 15kg (Electronics).
        # Points = 2 listings * 5 + 1 donation_completed * 30 = 40.
        self.assertEqual(profile_donor['impact']['total_co2_saved'], 15.0)
        self.assertEqual(profile_donor['impact']['impact_points'], 40)
        
        # 4. Check claimer profile: items_diverted = 1 (claimed 1 item)
        profile_claimer = self.client.get('/api/users/profile', headers=headers_claimer).get_json()
        self.assertEqual(profile_claimer['impact']['total_co2_saved'], 15.0)
        self.assertFalse(profile_claimer['impact']['badges']['waste_warrior']['earned']) # Needs 3+

    def test_google_oauth_flow(self):
        # Temporarily clear environment variables to test mock redirection
        orig_id = os.environ.pop('GOOGLE_CLIENT_ID', None)
        orig_secret = os.environ.pop('GOOGLE_CLIENT_SECRET', None)
        
        try:
            # 1. Test redirect to mock screen when environment variables are not set
            res = self.client.get('/api/auth/oauth/google')
            self.assertEqual(res.status_code, 302)
            self.assertTrue(res.headers['Location'].endswith('/api/auth/oauth/google/mock'))
            
            # 2. Test mock screen rendering
            res = self.client.get('/api/auth/oauth/google/mock')
            self.assertEqual(res.status_code, 200)
            
            # 3. Test mock callback login/registration
            res = self.client.get('/api/auth/oauth/google/mock/callback?email=oauth_test@example.com&name=OAuth%20Test')
            self.assertEqual(res.status_code, 302)
            
            location = res.headers['Location']
            self.assertIn('?token=', location)
            self.assertIn('&id=', location)
            self.assertIn('&username=oauth_test', location)
            
            # Extract token from redirect URL
            import urllib.parse as urlparse
            parsed = urlparse.urlparse(location)
            params = urlparse.parse_qs(parsed.query)
            token = params['token'][0]
            user_id = int(params['id'][0])
            username = params['username'][0]
            
            # Verify we can access the profile with this token
            headers = {'Authorization': f'Bearer {token}'}
            profile_res = self.client.get('/api/users/profile', headers=headers)
            self.assertEqual(profile_res.status_code, 200)
            profile_data = profile_res.get_json()
            self.assertEqual(profile_data['user']['email'], 'oauth_test@example.com')
            self.assertEqual(profile_data['user']['username'], 'oauth_test')
        finally:
            # Restore environment variables
            if orig_id is not None:
                os.environ['GOOGLE_CLIENT_ID'] = orig_id
            if orig_secret is not None:
                os.environ['GOOGLE_CLIENT_SECRET'] = orig_secret

if __name__ == '__main__':
    unittest.main()
