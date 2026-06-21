import os
import uuid
import datetime
import jwt
import requests

# Load local .env variables if present
def load_env_vars():
    try:
        if app and app.config.get('TESTING'):
            return
    except NameError:
        pass

    env_path = os.path.join(os.path.dirname(__file__), '.env')
    if os.path.exists(env_path):
        with open(env_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, val = line.split('=', 1)
                    os.environ[key.strip()] = val.strip().strip('"').strip("'")

# Run it initially at startup
load_env_vars()
from functools import wraps
from flask import Flask, request, jsonify, render_template, send_from_directory, redirect
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from db import get_db_connection
from recommendation import get_recommendations

app = Flask(
    __name__,
    static_folder='static',
    template_folder='templates'
)
app.config['SECRET_KEY'] = 'circular_economy_secret_key_2026_safe_guard_xyz'

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 4 * 1024 * 1024 # 4MB max limit

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ----------------- RATE LIMITER -----------------
# Protects auth and upload endpoints from abuse / brute-force
limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    default_limits=["200 per day", "60 per hour"],
    storage_uri="memory://"
)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ----------------- JWT AUTHENTICATION MIDDLEWARE -----------------

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        # Check authorization header
        if 'Authorization' in request.headers:
            auth_header = request.headers['Authorization']
            if auth_header.startswith('Bearer '):
                token = auth_header.split(' ')[1]
                
        if not token:
            return jsonify({'message': 'Authorization token is missing!'}), 401
            
        try:
            data = jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
            conn = get_db_connection()
            current_user = conn.execute(
                "SELECT id, username, email FROM users WHERE id = ?", (data['user_id'],)
            ).fetchone()
            conn.close()
            
            if not current_user:
                return jsonify({'message': 'Invalid user token!'}), 401
                
            # Convert to dict
            current_user = dict(current_user)
        except jwt.ExpiredSignatureError:
            return jsonify({'message': 'Token has expired!'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'message': 'Token is invalid!'}), 401
        except Exception as e:
            return jsonify({'message': f'Authentication error: {str(e)}'}), 401
            
        return f(current_user, *args, **kwargs)
        
    return decorated

# ----------------- ROOT AND STATIC FILE SERVING -----------------

@app.route('/')
def home():
    return render_template('index.html')

# ----------------- AUTHENTICATION ENDPOINTS -----------------

@app.route('/api/auth/register', methods=['POST'])
@limiter.limit("5 per minute")
def register():
    data = request.get_json() or {}
    username = data.get('username', '').strip()
    email = data.get('email', '').strip()
    password = data.get('password', '')
    
    if not username or not email or not password:
        return jsonify({'message': 'All fields (username, email, password) are required.'}), 400
        
    if len(password) < 6:
        return jsonify({'message': 'Password must be at least 6 characters long.'}), 400
        
    password_hash = generate_password_hash(password)
    
    conn = get_db_connection()
    try:
        conn.execute(
            "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
            (username, email, password_hash)
        )
        conn.commit()
        return jsonify({'message': 'User registered successfully. You can now log in!'}), 201
    except sqlite3.IntegrityError as e:
        # Check if username or email already exists
        err_msg = str(e)
        if 'users.username' in err_msg or 'username' in err_msg:
            return jsonify({'message': 'Username already exists.'}), 409
        elif 'users.email' in err_msg or 'email' in err_msg:
            return jsonify({'message': 'Email address already registered.'}), 409
        else:
            return jsonify({'message': 'User already exists.'}), 409
    except Exception as e:
        return jsonify({'message': f'Server error: {str(e)}'}), 500
    finally:
        conn.close()

@app.route('/api/auth/login', methods=['POST'])
@limiter.limit("10 per minute")
def login():
    data = request.get_json() or {}
    email_or_username = data.get('identity', '').strip()
    password = data.get('password', '')
    
    if not email_or_username or not password:
        return jsonify({'message': 'Identity and password are required.'}), 400
        
    conn = get_db_connection()
    user = conn.execute(
        "SELECT * FROM users WHERE email = ? OR username = ?",
        (email_or_username, email_or_username)
    ).fetchone()
    conn.close()
    
    if not user or not check_password_hash(user['password_hash'], password):
        return jsonify({'message': 'Invalid username/email or password.'}), 401
        
    # Generate JWT token valid for 24 hours
    token_payload = {
        'user_id': user['id'],
        'username': user['username'],
        'email': user['email'],
        'exp': datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=24)
    }
    
    token = jwt.encode(token_payload, app.config['SECRET_KEY'], algorithm='HS256')
    # Make sure token is string
    if isinstance(token, bytes):
        token = token.decode('utf-8')
        
    return jsonify({
        'token': token,
        'user': {
            'id': user['id'],
            'username': user['username'],
            'email': user['email']
        }
    }), 200


# ----------------- GOOGLE OAUTH ENDPOINTS -----------------

def handle_oauth_user(email, name):
    conn = get_db_connection()
    try:
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not user:
            # Create username from email prefix
            username = email.split('@')[0].replace('.', '_').replace('-', '_')
            if not username:
                username = "google_user"
            
            # Prevent conflicts
            existing = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
            if existing:
                username = f"{username}_{uuid.uuid4().hex[:4]}"
            
            # Generate a secure randomized password hash
            pwd_hash = generate_password_hash(uuid.uuid4().hex)
            
            conn.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                (username, email, pwd_hash)
            )
            conn.commit()
            user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
            
        user_dict = dict(user)
    except Exception as e:
        conn.close()
        return jsonify({'message': f'Database lookup/insertion error: {str(e)}'}), 500
    finally:
        conn.close()
        
    # Generate JWT token valid for 24 hours
    token_payload = {
        'user_id': user_dict['id'],
        'username': user_dict['username'],
        'email': user_dict['email'],
        'exp': datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=24)
    }
    
    token = jwt.encode(token_payload, app.config['SECRET_KEY'], algorithm='HS256')
    if isinstance(token, bytes):
        token = token.decode('utf-8')
        
    # Redirect back to SPA home page with auth credentials in URL search
    return redirect(f"/?token={token}&id={user_dict['id']}&username={user_dict['username']}")

@app.route('/api/auth/oauth/google')
def google_auth():
    load_env_vars()
    google_client_id = os.environ.get('GOOGLE_CLIENT_ID')
    google_client_secret = os.environ.get('GOOGLE_CLIENT_SECRET')
    
    if not google_client_id or not google_client_secret:
        # Fallback to local dev mock flow
        return redirect('/api/auth/oauth/google/mock')
        
    redirect_uri = request.url_root.rstrip('/') + '/api/auth/oauth/google/callback'
    google_auth_url = (
        "https://accounts.google.com/o/oauth2/v2/auth?"
        "response_type=code&"
        f"client_id={google_client_id}&"
        f"redirect_uri={redirect_uri}&"
        "scope=openid%20profile%20email"
    )
    return redirect(google_auth_url)

@app.route('/api/auth/oauth/google/callback')
def google_callback():
    load_env_vars()
    google_client_id = os.environ.get('GOOGLE_CLIENT_ID')
    google_client_secret = os.environ.get('GOOGLE_CLIENT_SECRET')
    
    if not google_client_id or not google_client_secret:
        return redirect('/api/auth/oauth/google/mock')
        
    code = request.args.get('code')
    if not code:
        return "Authorization code missing from Google redirect", 400
        
    redirect_uri = request.url_root.rstrip('/') + '/api/auth/oauth/google/callback'
    
    # Exchange authorization code for token
    token_url = "https://oauth2.googleapis.com/token"
    data = {
        'code': code,
        'client_id': google_client_id,
        'client_secret': google_client_secret,
        'redirect_uri': redirect_uri,
        'grant_type': 'authorization_code'
    }
    
    try:
        token_res = requests.post(token_url, data=data)
        if token_res.status_code != 200:
            return f"Failed to retrieve access token from Google: {token_res.text}", 400
            
        token_data = token_res.json()
        access_token = token_data.get('access_token')
        
        if not access_token:
            return "Access token not found in Google response", 400
            
        # Get user info
        userinfo_url = "https://www.googleapis.com/oauth2/v3/userinfo"
        headers = {'Authorization': f'Bearer {access_token}'}
        userinfo_res = requests.get(userinfo_url, headers=headers)
        
        if userinfo_res.status_code != 200:
            return "Failed to fetch user details from Google", 400
            
        user_info = userinfo_res.json()
        email = user_info.get('email')
        name = user_info.get('name') or user_info.get('given_name') or email.split('@')[0]
        
        if not email:
            return "Google account has no associated email", 400
            
        return handle_oauth_user(email, name)
        
    except Exception as e:
        return f"OAuth callback error: {str(e)}", 500

@app.route('/api/auth/oauth/google/mock')
def google_mock():
    return render_template('mock_google.html')

@app.route('/api/auth/oauth/google/mock/callback', methods=['GET', 'POST'])
def google_mock_callback():
    email = (request.args.get('email') or request.form.get('email', '')).strip()
    name = (request.args.get('name') or request.form.get('name', '')).strip()
    
    if not email:
        return "Email is required for Google mock login", 400
    if not name:
        name = email.split('@')[0]
        
    return handle_oauth_user(email, name)


# ----------------- UPLOAD ENDPOINT -----------------

@app.route('/api/upload', methods=['POST'])
@limiter.limit("30 per hour")
@token_required
def upload_file(current_user):
    if 'image' not in request.files:
        return jsonify({'message': 'No file part in the request.'}), 400
    file = request.files['image']
    if file.filename == '':
        return jsonify({'message': 'No selected file.'}), 400
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        unique_filename = f"{uuid.uuid4().hex}_{filename}"
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        file.save(file_path)
        return jsonify({
            'message': 'File uploaded successfully!',
            'image_url': f'/static/uploads/{unique_filename}'
        }), 200
    return jsonify({'message': 'File type not allowed. Supported types: PNG, JPG, JPEG, GIF, WEBP.'}), 400

# ----------------- PRODUCT ENDPOINTS -----------------

@app.route('/api/products', methods=['GET'])
def get_products():
    category = request.args.get('category')
    p_type = request.args.get('type')  # 'sale', 'donation'
    condition = request.args.get('condition')
    search_query = request.args.get('q', '').strip()

    # --- Pagination & Sorting ---
    try:
        page = max(1, int(request.args.get('page', 1)))
        limit = min(50, max(1, int(request.args.get('limit', 12))))
    except (ValueError, TypeError):
        page = 1
        limit = 12

    SORTABLE_FIELDS = {'created_at', 'price', 'name'}
    sort_by = request.args.get('sort_by', 'created_at')
    if sort_by not in SORTABLE_FIELDS:
        sort_by = 'created_at'
    order = 'ASC' if request.args.get('order', 'desc').lower() == 'asc' else 'DESC'
    offset = (page - 1) * limit

    conn = get_db_connection()

    base_where = """
        FROM products p
        JOIN users u ON p.user_id = u.id
        WHERE p.status = 'available'
    """
    params = []

    if category:
        base_where += " AND p.category = ?"
        params.append(category)
    if p_type:
        base_where += " AND p.type = ?"
        params.append(p_type)
    if condition:
        base_where += " AND p.condition = ?"
        params.append(condition)
    if search_query:
        base_where += " AND (p.name LIKE ? OR p.description LIKE ?)"
        params.append(f"%{search_query}%")
        params.append(f"%{search_query}%")

    # Count total records for pagination metadata
    total = conn.execute(f"SELECT COUNT(*) {base_where}", params).fetchone()[0]
    total_pages = max(1, (total + limit - 1) // limit)

    data_query = (
        f"SELECT p.*, u.username as owner_name {base_where}"
        f" ORDER BY p.{sort_by} {order}"
        f" LIMIT ? OFFSET ?"
    )
    products = conn.execute(data_query, params + [limit, offset]).fetchall()
    conn.close()

    return jsonify({
        'products': [dict(row) for row in products],
        'pagination': {
            'page': page,
            'limit': limit,
            'total': total,
            'total_pages': total_pages,
            'has_next': page < total_pages,
            'has_prev': page > 1
        }
    }), 200

@app.route('/api/products/<int:product_id>', methods=['GET'])
def get_product(product_id):
    conn = get_db_connection()
    product = conn.execute(
        """
        SELECT p.*, u.username as owner_name, u.email as owner_email 
        FROM products p 
        JOIN users u ON p.user_id = u.id 
        WHERE p.id = ?
        """,
        (product_id,)
    ).fetchone()
    conn.close()
    
    if not product:
        return jsonify({'message': 'Product not found.'}), 404
        
    product_dict = dict(product)
    
    # Get recommendations
    recommendations = get_recommendations(product_id)
    product_dict['recommendations'] = recommendations
    
    return jsonify(product_dict), 200

@app.route('/api/products', methods=['POST'])
@token_required
def create_product(current_user):
    data = request.get_json() or {}
    name = data.get('name', '').strip()
    description = data.get('description', '').strip()
    category = data.get('category', '').strip()
    condition = data.get('condition', '').strip()
    price = data.get('price', 0.0)
    p_type = data.get('type', '').strip() # 'sale' or 'donation'
    image_url = data.get('image_url', '').strip()
    
    if not name or not description or not category or not condition or not p_type:
        return jsonify({'message': 'All product details (name, description, category, condition, type) are required.'}), 400
        
    if p_type not in ['sale', 'donation']:
        return jsonify({'message': 'Type must be either sale or donation.'}), 400
        
    if condition not in ['New', 'Like New', 'Good', 'Fair', 'Poor']:
        return jsonify({'message': 'Invalid condition value.'}), 400
        
    try:
        price = float(price)
        if price < 0:
            return jsonify({'message': 'Price cannot be negative.'}), 400
    except ValueError:
        return jsonify({'message': 'Price must be a valid number.'}), 400
        
    if p_type == 'donation':
        price = 0.0
        
    conn = get_db_connection()
    try:
        cursor = conn.execute(
            """
            INSERT INTO products (user_id, name, description, category, condition, price, type, image_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (current_user['id'], name, description, category, condition, price, p_type, image_url)
        )
        conn.commit()
        product_id = cursor.lastrowid
        return jsonify({'message': 'Product listed successfully!', 'product_id': product_id}), 201
    except Exception as e:
        return jsonify({'message': f'Database error: {str(e)}'}), 500
    finally:
        conn.close()

# ----------------- TRANSACTION ENDPOINTS -----------------

@app.route('/api/products/<int:product_id>/purchase', methods=['POST'])
@token_required
def purchase_product(current_user, product_id):
    conn = get_db_connection()
    try:
        product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        
        if not product:
            return jsonify({'message': 'Product not found.'}), 404
            
        if product['status'] != 'available':
            return jsonify({'message': 'Product is no longer available.'}), 400
            
        if product['user_id'] == current_user['id']:
            return jsonify({'message': 'You cannot buy or claim your own listed product.'}), 400
            
        seller_id = product['user_id']
        p_type = product['type']
        price = product['price']
        
        transaction_type = 'purchase' if p_type == 'sale' else 'donation'
        new_status = 'sold' if p_type == 'sale' else 'claimed'
        
        # Insert transaction
        conn.execute(
            """
            INSERT INTO transactions (product_id, buyer_id, seller_id, transaction_type, price)
            VALUES (?, ?, ?, ?, ?)
            """,
            (product_id, current_user['id'], seller_id, transaction_type, price)
        )
        
        # Update product status
        conn.execute(
            "UPDATE products SET status = ? WHERE id = ?",
            (new_status, product_id)
        )
        
        conn.commit()
        
        action_word = "purchased" if p_type == "sale" else "claimed"
        return jsonify({'message': f'Success! You have successfully {action_word} this item.'}), 200
        
    except Exception as e:
        conn.rollback()
        return jsonify({'message': f'Transaction failed: {str(e)}'}), 500
    finally:
        conn.close()

# ----------------- USER PROFILE DATA ENDPOINT -----------------

@app.route('/api/users/profile', methods=['GET'])
@token_required
def get_user_profile(current_user):
    conn = get_db_connection()
    try:
        user_id = current_user['id']
        
        # 1. User details
        user_info = conn.execute("SELECT username, email, created_at FROM users WHERE id = ?", (user_id,)).fetchone()
        
        # 2. Active Listings
        listings = conn.execute(
            "SELECT * FROM products WHERE user_id = ? ORDER BY created_at DESC", (user_id,)
        ).fetchall()
        
        # 3. Purchases/Claims
        purchases = conn.execute(
            """
            SELECT p.*, t.created_at as tx_date, t.transaction_type, u.username as owner_name
            FROM transactions t
            JOIN products p ON t.product_id = p.id
            JOIN users u ON p.user_id = u.id
            WHERE t.buyer_id = ?
            ORDER BY t.created_at DESC
            """, (user_id,)
        ).fetchall()
        
        # 4. Donations made (listed by this user, type = 'donation', and status = 'claimed')
        donations = conn.execute(
            """
            SELECT p.*, t.created_at as tx_date, u.username as claimer_name
            FROM transactions t
            JOIN products p ON t.product_id = p.id
            JOIN users u ON t.buyer_id = u.id
            WHERE t.seller_id = ? AND t.transaction_type = 'donation'
            ORDER BY t.created_at DESC
            """, (user_id,)
        ).fetchall()
        
        # Convert Rows to Dictionaries for processing
        listings_dicts = [dict(row) for row in listings]
        purchases_dicts = [dict(row) for row in purchases]
        donations_dicts = [dict(row) for row in donations]

        # CO2 saved factor per category (kg of CO2)
        CO2_SAVED_BY_CATEGORY = {
            'Electronics': 15.0,
            'Books': 2.0,
            'Clothing': 8.0,
            'Furniture': 30.0,
            'Home & Kitchen': 10.0,
            'Sports': 12.0,
            'Others': 5.0
        }

        listings_count = len(listings_dicts)
        purchases_completed = len(purchases_dicts)
        donations_completed = len(donations_dicts)
        sales_completed = len([l for l in listings_dicts if l['type'] == 'sale' and l['status'] == 'sold'])

        # Calculate CO2 offsets
        co2_purchased = sum(CO2_SAVED_BY_CATEGORY.get(p['category'], 5.0) for p in purchases_dicts)
        co2_donated = sum(CO2_SAVED_BY_CATEGORY.get(d['category'], 5.0) for d in donations_dicts)
        co2_sold = sum(CO2_SAVED_BY_CATEGORY.get(s['category'], 5.0) for s in listings_dicts if s['type'] == 'sale' and s['status'] == 'sold')
        
        total_co2_saved = round(co2_purchased + co2_donated + co2_sold, 1)
        items_diverted = listings_count + purchases_completed

        # Calculate composite Impact Points:
        # 5pts per listing, 15pts per purchase/claim, 20pts per sale completed, 30pts per donation completed
        impact_points = (listings_count * 5) + (purchases_completed * 15) + (sales_completed * 20) + (donations_completed * 30)

        # Calculate Badges checklist
        badges = {
            'eco_pioneer': {
                'earned': listings_count > 0,
                'title': 'Eco Pioneer',
                'description': 'Listed at least one item on LoopMarket'
            },
            'waste_warrior': {
                'earned': purchases_completed >= 3,
                'title': 'Waste Warrior',
                'description': 'Bought or claimed 3+ pre-loved products'
            },
            'green_donor': {
                'earned': donations_completed >= 1,
                'title': 'Green Donor',
                'description': 'Shared an item that was successfully claimed'
            },
            'circular_legend': {
                'earned': impact_points >= 100,
                'title': 'Circular Legend',
                'description': 'Accumulated over 100 Circular Impact points'
            }
        }

        return jsonify({
            'user': dict(user_info),
            'listings': listings_dicts,
            'purchases': purchases_dicts,
            'donations': donations_dicts,
            'impact': {
                'total_co2_saved': total_co2_saved,
                'items_diverted': items_diverted,
                'impact_points': impact_points,
                'badges': badges
            }
        }), 200
    except Exception as e:
        return jsonify({'message': f'Error fetching profile: {str(e)}'}), 500
    finally:
        conn.close()

# Flask requires sqlite3 module to throw SQLite errors
import sqlite3

# ----------------- PLATFORM STATS ENDPOINT -----------------

CO2_WEIGHTS = {
    'Electronics': 15.0,
    'Furniture': 30.0,
    'Clothing': 5.0,
    'Books': 2.0,
    'Sports': 8.0,
    'Home & Kitchen': 10.0,
    'Others': 5.0
}

@app.route('/api/stats', methods=['GET'])
def get_platform_stats():
    """
    Public endpoint returning platform-wide aggregate metrics.
    Useful for a homepage impact counter or admin dashboard.
    Demonstrates multi-table SQL aggregation in a single query.
    """
    conn = get_db_connection()
    try:
        # Core counts
        total_users       = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        total_listings    = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        active_listings   = conn.execute("SELECT COUNT(*) FROM products WHERE status = 'available'").fetchone()[0]
        total_transactions = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
        donations_made    = conn.execute(
            "SELECT COUNT(*) FROM transactions WHERE transaction_type = 'donation'"
        ).fetchone()[0]

        # CO2 saved: sum weight per category for every completed transaction
        tx_rows = conn.execute("""
            SELECT p.category, COUNT(*) as cnt
            FROM transactions t
            JOIN products p ON p.id = t.product_id
            GROUP BY p.category
        """).fetchall()

        total_co2 = sum(
            CO2_WEIGHTS.get(row['category'], 5.0) * row['cnt']
            for row in tx_rows
        )

        # Category breakdown of active listings (for charts / visualisation)
        cat_rows = conn.execute("""
            SELECT category, COUNT(*) as count
            FROM products
            WHERE status = 'available'
            GROUP BY category
            ORDER BY count DESC
        """).fetchall()

        # Most recent 5 listings (for homepage feed)
        recent = conn.execute("""
            SELECT p.id, p.name, p.category, p.type, p.price, u.username as owner
            FROM products p
            JOIN users u ON u.id = p.user_id
            WHERE p.status = 'available'
            ORDER BY p.created_at DESC
            LIMIT 5
        """).fetchall()

        return jsonify({
            'platform': {
                'total_users':        total_users,
                'total_listings':     total_listings,
                'active_listings':    active_listings,
                'total_transactions': total_transactions,
                'donations_made':     donations_made,
                'total_co2_saved_kg': round(total_co2, 2)
            },
            'categories': [dict(r) for r in cat_rows],
            'recent_listings': [dict(r) for r in recent]
        }), 200
    except Exception as e:
        return jsonify({'message': f'Stats error: {str(e)}'}), 500
    finally:
        conn.close()


if __name__ == '__main__':
    # Make sure static and template dirs exist
    os.makedirs('static/css', exist_ok=True)
    os.makedirs('static/js', exist_ok=True)
    os.makedirs('templates', exist_ok=True)

    app.run(debug=True, port=5000)
