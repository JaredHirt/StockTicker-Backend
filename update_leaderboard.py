import firebase_admin
from firebase_admin import credentials, firestore
import os
import json

# 1. Initialize
key_content = os.environ.get('FIREBASE_CREDENTIALS')
if key_content:
    cred = credentials.Certificate(json.loads(key_content))
    firebase_admin.initialize_app(cred)
    db = firestore.client()
else:
    try:
        cred = credentials.Certificate('firebase_key.json') 
        firebase_admin.initialize_app(cred)
        db = firestore.client()
    except:
        print("❌ Error: No credentials found.")
        exit()

def update_leaderboard():
    print("📊 Calculating Leaderboard...")
    
    market_ref = db.collection('game_state').document('current_market')
    market_data = market_ref.get().to_dict() or {}
    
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
            val = qty * (price / 100.0)
            stock_value += val
            
        net_worth = cash + stock_value
        
        # --- THE IMPORTANT PART ---
        # We must save the "stocks" dictionary so the frontend can read it.
        leaderboard.append({
            'id': uid,
            'name': name,
            'net_worth': int(net_worth),
            'cash': int(cash),
            'stocks': { 
                'Gold': stocks.get('Gold', 0),
                'Silver': stocks.get('Silver', 0),
                'Oil': stocks.get('Oil', 0),
                'Bonds': stocks.get('Bonds', 0),
                'Industrial': stocks.get('Industrial', 0),
                'Grain': stocks.get('Grain', 0)
            }
        })

    # Sort and Save
    leaderboard.sort(key=lambda x: x['net_worth'], reverse=True)
    top_list = leaderboard[:100]
    
    db.collection('game_state').document('leaderboard').set({
        'updatedAt': firestore.SERVER_TIMESTAMP,
        'all_players': top_list
    })
    
    print(f"✅ Leaderboard updated with {len(top_list)} players.")

if __name__ == "__main__":
    update_leaderboard()