import firebase_admin
from firebase_admin import credentials, firestore
import random
import os
import json
import time # <--- Added for timestamp generation
from datetime import datetime
import pytz

# 1. Initialize Connection
key_content = os.environ.get('FIREBASE_CREDENTIALS')

if key_content:
    cred_dict = json.loads(key_content)
    cred = credentials.Certificate(cred_dict)
    firebase_admin.initialize_app(cred)
    db = firestore.client()
else:
    print("No credentials found. Exiting.")
    exit()

def roll_dice():
    # 2. Check Time (PST) - 8am to 8pm
    tz = pytz.timezone('US/Pacific')
    now = datetime.now(tz)
    
    # --- SCHEDULE LOCK ---
    if not (8 <= now.hour <= 20):
        print(f"Market Closed. Time in BC: {now.strftime('%H:%M')}")
        return

    # 3. Game Logic
    stocks = ['Gold', 'Silver', 'Oil', 'Bonds', 'Industrial', 'Grain']
    actions = ['UP', 'DOWN', 'DIVIDEND']
    amounts = [5, 10, 20]

    selected_stock = random.choice(stocks)
    selected_action = random.choice(actions)
    selected_amount = random.choice(amounts)

    # 4. Process Logic
    transaction = db.transaction()
    market_ref = db.collection('game_state').document('current_market')
    history_ref = db.collection('history') # This is the "Feed" (text logs)
    graph_ref = db.collection('game_state').document('market_history') # This is the "Graph" (data points)

    @firestore.transactional
    def update_in_transaction(transaction, market_ref):
        # Get current prices or set defaults
        snapshot = market_ref.get(transaction=transaction)
        prices = snapshot.to_dict() or {s: 100 for s in stocks}

        current_price = prices.get(selected_stock, 100)
        message = f"{selected_stock} {selected_action} {selected_amount}"
        
        # Track what kind of event needs to happen to user portfolios
        event_type = None # 'dividend', 'split', 'crash', or None

        if selected_action == 'DIVIDEND':
            # New Rule: 100 is now included
            if current_price >= 100:
                event_type = 'dividend'
            else:
                event_type = None
                message += f" (SKIPPED: Price {current_price} is below 100)"
                print(f"Dividend skipped for {selected_stock} (Price: {current_price})")

        else:
            # UP / DOWN Logic
            if selected_action == 'UP':
                current_price += selected_amount
            elif selected_action == 'DOWN':
                current_price -= selected_amount

            # === RULE: SPLIT AT 200, CRASH AT 0 ===
            if current_price >= 200:
                current_price = 100 # Reset to 100
                event_type = 'split'
                message += " (SPLIT! Shares Doubled!)"
            elif current_price <= 0:
                current_price = 100 # Reset to 100
                event_type = 'crash'
                message += " (CRASH! Shares Wiped!)"
            
            # Update Price in DB
            transaction.update(market_ref, {selected_stock: current_price})
            prices[selected_stock] = current_price

        # --- HANDLE USER PORTFOLIOS ---
        if event_type:
            print(f"Processing Event: {event_type} for {selected_stock}")
            users = db.collection('users').stream()
            count = 0
            
            for user in users:
                data = user.to_dict()
                user_stocks = data.get('stocks', {})
                owned = user_stocks.get(selected_stock, 0)

                if owned > 0:
                    if event_type == 'dividend':
                        # Pay Cash: Amount is in cents, Wallet is in Dollars.
                        # Dividend 20 = $0.20 per share
                        payout = owned * (selected_amount / 100.0)
                        new_cash = data.get('cash', 0) + payout
                        db.collection('users').document(user.id).update({'cash': new_cash})
                        count += 1
                        
                    elif event_type == 'split':
                        # Double Shares
                        new_shares = owned * 2
                        db.collection('users').document(user.id).update({f'stocks.{selected_stock}': new_shares})
                        count += 1
                        
                    elif event_type == 'crash':
                        # Wipe Shares
                        db.collection('users').document(user.id).update({f'stocks.{selected_stock}': 0})
                        count += 1
            
            if event_type == 'dividend': message += f" (Paid {count} players)"

        # --- SAVE TEXT LOG (For the scrolling feed) ---
        transaction.set(history_ref.document(), {
            'timestamp': firestore.SERVER_TIMESTAMP,
            'message': message,
            'stock': selected_stock,
            'action': selected_action,
            'amount': selected_amount,
            'snapshot': prices 
        })

        # --- SAVE GRAPH DATA (For the visual charts) ---
        # 1. Fetch existing history array (Outside transaction for simplicity, or inside if strictly consistent)
        # Note: Ideally, read this inside transaction, but for a game, a separate write is fine to reduce conflict.
        
        # We perform a "Get" on the graph doc to append properly
        graph_snap = graph_ref.get()
        if graph_snap.exists:
            graph_data = graph_snap.to_dict().get('points', [])
        else:
            graph_data = []

        # 2. Append new point
        new_point = {
            'ts': int(time.time() * 1000), # Current time in ms
            'prices': prices.copy()        # Copy of current prices
        }
        graph_data.append(new_point)

        # 3. Trim to last 72 hours (Optimization)
        if len(graph_data) > 72:
            graph_data = graph_data[-72:]

        # 4. Save back
        graph_ref.set({'points': graph_data})
        
        print(f"Success: {message}")

    update_in_transaction(transaction, market_ref)

if __name__ == "__main__":
    roll_dice()