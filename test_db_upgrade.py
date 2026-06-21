import requests, json

BASE = 'http://127.0.0.1:5000'

# 1. Stats endpoint
r = requests.get(f'{BASE}/api/stats')
data = r.json()
p = data['platform']
print('=== GET /api/stats ===')
print(f'HTTP Status       : {r.status_code}')
print('Platform Metrics  :')
print(f'  Total Users       : {p["total_users"]}')
print(f'  Total Listings    : {p["total_listings"]}')
print(f'  Active Listings   : {p["active_listings"]}')
print(f'  Total Transactions: {p["total_transactions"]}')
print(f'  Donations Made    : {p["donations_made"]}')
print(f'  CO2 Saved         : {p["total_co2_saved_kg"]} kg')

print()
print('Category Breakdown:')
for cat in data['categories']:
    print(f'  {cat["category"]:<20}: {cat["count"]} listing(s)')

print()
print('Recent Listings (last 5):')
for item in data['recent_listings']:
    print(f'  [{item["type"]}] {item["name"]} - {item["category"]} by @{item["owner"]}')

# 2. Verify updated_at column exists
print()
login = requests.post(f'{BASE}/api/auth/login', json={'identity': 'warrior@eco.org', 'password': 'password'})
token = login.json()['token']
headers = {'Authorization': f'Bearer {token}'}
products = requests.get(f'{BASE}/api/products?limit=1', headers=headers).json()
sample = products['products'][0]
print('=== updated_at column check ===')
print(f'  Product   : {sample["name"]}')
print(f'  created_at: {sample["created_at"]}')
print(f'  updated_at: {sample["updated_at"]}')
assert 'updated_at' in sample, 'updated_at column missing!'
print()
print('All checks passed!')
