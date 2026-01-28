import firebase_admin
from firebase_admin import credentials, firestore
import os
import json

# 1. Initialize (Same as your other scripts)
key_content = os.environ.get('FIREBASE_CREDENTIALS')
if key_content:
    cred = credentials.Certificate(json.loads(key_content))
    firebase_admin.initialize_app(cred)
    db = firestore.client()
else:
    # Local fallback
    try:
        cred = credentials.Certificate('firebase_key.json') 
        firebase_admin.initialize_app(cred)
        db = firestore.client()
    except:
        print("❌ Error: No credentials found.")
        exit()

def update_leaderboard():
    print("📊 Calculating Leaderboard...")
    
    # 2. Get Current Stock Prices (1 Read)
    market_ref = db.collection('game_state').document('current_market')
    market_data = market_ref.get().to_dict() or {}
    
    # 3. Get All Users (N Reads - We do this so clients don't have to)
    users_ref = db.collection('users')
    docs = users_ref.stream()
    
    leaderboard = []
    
    for doc in docs:
        data = doc.to_dict()
        uid = doc.id
        name = data.get('name', 'Anonymous')
        cash = data.get('cash', 0)
        stocks = data.get('stocks', {})
        
        # Calculate Net Worth
        stock_value = 0
        for stock_name, qty in stocks.items():
            price = market_data.get(stock_name, 100)
            # Price is in cents? If your DB stores 100 as $1.00, then divide by 100.
            # Based on your previous code, price 100 = $1.00.
            val = qty * (price / 100.0)
            stock_value += val
            
        net_worth = cash + stock_value
        
        leaderboard.append({
            'id': uid,
            'name': name,
            'net_worth': int(net_worth), # Store as Int for cleaner JSON
            'cash': int(cash),
            'gold': stocks.get('Gold', 0)
        })

    # 4. Sort by Net Worth (Highest First)
    leaderboard.sort(key=lambda x: x['net_worth'], reverse=True)
    
    # 5. Save Top 50 to a SINGLE Document (1 Write)
    # We save this to 'game_state/leaderboard'
    top_50 = leaderboard[:50]
    
    db.collection('game_state').document('leaderboard').set({
        'updatedAt': firestore.SERVER_TIMESTAMP,
        'all_players': top_50
    })
    
    print(f"✅ Leaderboard updated with {len(top_50)} players.")

if __name__ == "__main__":
    update_leaderboard()
