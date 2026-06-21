import requests

BASE = 'http://127.0.0.1:5000'

# Pagination test - page 1 limit 5
r = requests.get(f'{BASE}/api/products?page=1&limit=5&sort_by=price&order=asc')
data = r.json()
print('=== Pagination Test ===')
print(f'Status      : {r.status_code}')
pg = data['pagination']
print(f'Products    : {len(data["products"])} returned')
print(f'Page        : {pg["page"]} / {pg["total_pages"]}')
print(f'Total Items : {pg["total"]}')
print(f'Has Next    : {pg["has_next"]}')
print(f'Has Prev    : {pg["has_prev"]}')
print()

# Sort check - verify price asc order
prices = [p['price'] for p in data['products']]
print(f'Prices (asc): {prices}')
assert prices == sorted(prices), 'Prices not in ascending order!'
print('Sort order verified correctly!')
print()

# Rate limit test - exceed 5/min on register
print('=== Rate Limit Test (register, limit=5/min) ===')
for i in range(7):
    r2 = requests.post(f'{BASE}/api/auth/register',
        json={'username': f'spamuser{i}', 'email': f'spamuser{i}@test.com', 'password': 'testpass'})
    status = r2.status_code
    try:
        msg = r2.json().get('message', r2.json().get('error', ''))
    except Exception:
        msg = f'[Rate limited — HTTP {status}]'
    marker = '[BLOCKED]' if status == 429 else '[OK]'
    print(f'  Attempt {i+1}: HTTP {status}  {marker}  {msg[:60]}')

print()
print('=== All checks completed ===')
