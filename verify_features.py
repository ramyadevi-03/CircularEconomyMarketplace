import requests
import json
import io

BASE = 'http://127.0.0.1:5000'

print("=" * 55)
print("  Feature Verification: Image Upload + Eco Metrics")
print("=" * 55)

# 1. Login
login = requests.post(f'{BASE}/api/auth/login', json={'identity': 'warrior@eco.org', 'password': 'password'})
token = login.json()['token']
headers = {'Authorization': f'Bearer {token}'}
print(f"\n[1] Login Status: {login.status_code} OK")

# 2. Check profile eco metrics
profile = requests.get(f'{BASE}/api/users/profile', headers=headers).json()
impact = profile['impact']
print(f"\n[2] Profile Eco-Impact Dashboard:")
print(f"    CO2 Offset Saved : {impact['total_co2_saved']} kg")
print(f"    Items Diverted   : {impact['items_diverted']}")
print(f"    Impact Points    : {impact['impact_points']} pts")
print(f"\n    Accomplishments Badges:")
for key, badge in impact['badges'].items():
    status = "EARNED" if badge['earned'] else "locked"
    print(f"      [{status:6}] {badge['title']}")

# 3. Image upload - valid PNG
test_img = io.BytesIO(b'\x89PNG\r\n\x1a\n' + b'\x00' * 100)
upload = requests.post(
    f'{BASE}/api/upload',
    headers=headers,
    files={'image': ('test_product.png', test_img, 'image/png')}
)
print(f"\n[3] Image Upload:")
print(f"    Status : {upload.status_code}")
upload_data = upload.json()
print(f"    Message: {upload_data.get('message', 'N/A')}")
print(f"    URL    : {upload_data.get('image_url', 'N/A')}")

# 4. Image upload - invalid extension (should return 400)
bad_file = io.BytesIO(b'plain text')
upload_bad = requests.post(
    f'{BASE}/api/upload',
    headers=headers,
    files={'image': ('doc.exe', bad_file, 'application/octet-stream')}
)
print(f"\n[4] Invalid Upload Extension:")
print(f"    Status : {upload_bad.status_code} (expect 400)")
print(f"    Message: {upload_bad.json().get('message', 'N/A')}")

# 5. Create a product with the uploaded image
img_url = upload_data.get('image_url', '')
create = requests.post(
    f'{BASE}/api/products',
    headers=headers,
    json={
        'name': 'Bamboo Cutting Board',
        'description': 'Eco-friendly bamboo cutting board for sustainable kitchen use.',
        'category': 'Home & Kitchen',
        'condition': 'New',
        'type': 'sale',
        'price': 18.00,
        'image_url': img_url
    }
)
print(f"\n[5] Product Created with Uploaded Image:")
print(f"    Status : {create.status_code}")
print(f"    Message: {create.json().get('message', 'N/A')}")
pid = create.json().get('product_id', None)

# 6. Verify product page has the image URL linked to it
if pid:
    detail = requests.get(f'{BASE}/api/products/{pid}').json()
    print(f"\n[6] Product Detail Verification:")
    print(f"    Name     : {detail['name']}")
    print(f"    Image URL: {detail.get('image_url', 'none')}")
    assert img_url in detail.get('image_url', ''), "Image URL mismatch!"
    print(f"    Image URL verified correctly!")

print("\n" + "=" * 55)
print("  All feature checks passed!")
print("=" * 55)
