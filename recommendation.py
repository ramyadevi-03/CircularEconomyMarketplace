import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from db import get_db_connection

def get_recommendations(target_product_id, limit=4):
    """
    Get content-based product recommendations using TF-IDF and Cosine Similarity.
    
    Computes similarity between the product with target_product_id and all other
    active/available products.
    """
    conn = get_db_connection()
    try:
        # Fetch the target product details
        target_product = conn.execute(
            "SELECT * FROM products WHERE id = ?", (target_product_id,)
        ).fetchone()
        
        if not target_product:
            return []
            
        # Fetch all other available products
        other_products = conn.execute(
            "SELECT * FROM products WHERE id != ? AND status = 'available'", (target_product_id,)
        ).fetchall()
        
        if not other_products:
            return []
            
        # Convert sqlite3.Row items to standard dictionaries
        other_products_list = [dict(row) for row in other_products]
        target_dict = dict(target_product)
        
        # Build text description helper
        def build_text_repr(prod):
            # Combine name, description, category, and condition
            return f"{prod.get('name', '')} {prod.get('description', '')} {prod.get('category', '')} {prod.get('condition', '')}".lower()
            
        target_text = build_text_repr(target_dict)
        other_texts = [build_text_repr(p) for p in other_products_list]
        
        # Combine target text as the first element and others next
        all_texts = [target_text] + other_texts
        
        # Vectorize using TF-IDF
        vectorizer = TfidfVectorizer(stop_words='english')
        tfidf_matrix = vectorizer.fit_transform(all_texts)
        
        # Compute Cosine Similarity between target (index 0) and the rest
        cosine_sim = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:])
        
        # Flatten similarities array
        scores = cosine_sim.flatten()
        
        # Add score to each product dictionary
        for i, score in enumerate(scores):
            other_products_list[i]['similarity_score'] = float(score)
            
        # Sort by similarity score in descending order
        recommended_products = sorted(
            other_products_list,
            key=lambda x: x['similarity_score'],
            reverse=True
        )
        
        # Filter out very low similarity or just take the top items
        # Let's return the top N recommendations
        return recommended_products[:limit]
        
    except Exception as e:
        print(f"Error computing recommendations: {e}")
        # Fallback: get items in the same category
        try:
            target_category = conn.execute(
                "SELECT category FROM products WHERE id = ?", (target_product_id,)
            ).fetchone()
            
            if target_category:
                cat = target_category['category']
                fallback_items = conn.execute(
                    "SELECT * FROM products WHERE id != ? AND status = 'available' AND category = ? LIMIT ?",
                    (target_product_id, cat, limit)
                ).fetchall()
                if fallback_items:
                    return [dict(row) for row in fallback_items]
                    
            # Absolute fallback: just get any other active products
            fallback_items = conn.execute(
                "SELECT * FROM products WHERE id != ? AND status = 'available' LIMIT ?",
                (target_product_id, limit)
            ).fetchall()
            return [dict(row) for row in fallback_items]
        except Exception as fallback_err:
            print(f"Fallback recommendations error: {fallback_err}")
            return []
    finally:
        conn.close()
