import sqlite3
from werkzeug.security import generate_password_hash
from db import get_db_connection, init_db

def populate_mock_data():
    # Make sure DB schema is initialized
    init_db()
    
    conn = get_db_connection()
    try:
        # Create users
        users = [
            ("eco_warrior", "warrior@eco.org", generate_password_hash("password")),
            ("recycle_chef", "chef@loop.com", generate_password_hash("password")),
            ("tech_enthusiast", "geek@marketplace.com", generate_password_hash("password")),
        ]
        
        user_ids = {}
        for username, email, pwd_hash in users:
            try:
                cursor = conn.execute(
                    "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                    (username, email, pwd_hash)
                )
                user_ids[username] = cursor.lastrowid
            except sqlite3.IntegrityError:
                # Already exists
                row = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
                user_ids[username] = row['id']
                
        # Products
        products = [
            (
                user_ids["eco_warrior"],
                "Retro Canvas Backpack",
                "Classic retro style canvas backpack. Heavy duty material, perfect for daily commuting or school. Small scratch on the buckle, but in fully functioning condition.",
                "Clothing", "Good", 15.00, "sale", ""
            ),
            (
                user_ids["eco_warrior"],
                "Vintage Leather Jacket",
                "Brown vintage leather jacket, heavy canvas inner lining. Looks extremely style-conscious and retro. Medium size, matches casual clothes perfectly.",
                "Clothing", "Good", 45.00, "sale", ""
            ),
            (
                user_ids["recycle_chef"],
                "Introduction to Algorithms",
                "Third edition textbook on algorithms and data structures. No highlights, clean pages, slightly worn cover corners. Essential for CS students.",
                "Books", "Like New", 25.00, "sale", ""
            ),
            (
                user_ids["tech_enthusiast"],
                "Clean Code Book",
                "Clean Code: A Handbook of Agile Software Craftsmanship. Great reading for developers interested in code quality, patterns, and software craftsmanship. Paperback.",
                "Books", "Good", 12.50, "sale", ""
            ),
            (
                user_ids["tech_enthusiast"],
                "AirPods Pro (1st Gen)",
                "Authentic Apple AirPods Pro with active noise cancellation. Wireless charging case included, holds charge well. Cleaned and sanitized.",
                "Electronics", "Good", 65.00, "sale", ""
            ),
            (
                user_ids["tech_enthusiast"],
                "iPhone 11 (64GB)",
                "Unlocked iPhone 11 in black color. Screen has minor micro-scratches but touch and display work perfectly. Battery health is 84%. Comes with case.",
                "Electronics", "Fair", 180.00, "sale", ""
            ),
            (
                user_ids["eco_warrior"],
                "Ergonomic Office Chair",
                "Comfortable black mesh office chair with lumbar support and adjustable armrests. Gas lift works fine. Giving away because of moving out of town.",
                "Furniture", "Good", 0.00, "donation", ""
            ),
            (
                user_ids["recycle_chef"],
                "Slow Cooker (3 Quart)",
                "Brand new crock pot slow cooker, never opened or used. Box is slightly dented. Ideal for making stews, soups, and slow-braised recipes easily.",
                "Home & Kitchen", "New", 0.00, "donation", ""
            )
        ]
        
        # Clear existing products to prevent duplicates on repeated runs
        conn.execute("DELETE FROM products")
        conn.execute("DELETE FROM transactions")
        
        for user_id, name, desc, cat, cond, price, p_type, img_url in products:
            conn.execute(
                """
                INSERT INTO products (user_id, name, description, category, condition, price, type, image_url)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, name, desc, cat, cond, price, p_type, img_url)
            )
            
        conn.commit()
        print("Mock products populated successfully.")
    except Exception as e:
        conn.rollback()
        print(f"Error populating data: {e}")
    finally:
        conn.close()

if __name__ == '__main__':
    populate_mock_data()
