import firebase_admin
from firebase_admin import credentials, firestore
import random
import os
import json
from datetime import datetime
import pytz

# 1. Initialize Connection
# We fetch the secret key from GitHub Secrets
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
    # 2. Check Time (PST)
    tz = pytz.timezone('US/Pacific')
    now = datetime.now(tz)

    # --- SCHEDULE LOCK (CURRENTLY DISABLED FOR TESTING) ---
    # To enforce the 8am - 8pm schedule, remove the '#' from the next 3 lines:
    # if not (8 <= now.hour < 20):
    #     print(f"Market Closed. Time in BC: {now.strftime('%H:%M')}")
    #     return
    # ------------------------------------------------------

    # 3. Game Logic
    stocks = ['Gold', 'Silver', 'Oil', 'Bonds', 'Industrial', 'Grain']
    actions = ['UP', 'DOWN', 'DIVIDEND']
    amounts = [5, 10, 20]

    selected_stock = random.choice(stocks)
    selected_action = random.choice(actions)
    selected_amount = random.choice(amounts)

    # 4. Database Transaction
    transaction = db.transaction()
    market_ref = db.collection('game_state').document('current_market')
    history_ref = db.collection('history')

    @firestore.transactional
    def update_in_transaction(transaction, market_ref):
        snapshot = market_ref.get(transaction=transaction)
        prices = snapshot.to_dict()

        # Initialize if empty (First run)
        if not prices:
            prices = {s: 100 for s in stocks}

        current_price = prices.get(selected_stock, 100)
        message = f"{selected_stock} {selected_action} {selected_amount}"

        if selected_action == 'DIVIDEND':
            # Dividends are handled by the frontend notification for now
            pass
        else:
            if selected_action == 'UP':
                current_price += selected_amount
            elif selected_action == 'DOWN':
                current_price -= selected_amount

            # Rules: Split (100+) / Crash (0-)
            if current_price >= 100:
                current_price = 50 
                message += " (SPLIT!)"
            elif current_price <= 0:
                current_price = 100 
                message += " (CRASH!)"

            # Update DB and update our local variable for the snapshot
            transaction.update(market_ref, {selected_stock: current_price})
            prices[selected_stock] = current_price

        # SAVE HISTORY WITH SNAPSHOT (Required for Charts)
        transaction.set(history_ref.document(), {
            'timestamp': firestore.SERVER_TIMESTAMP,
            'message': message,
            'stock': selected_stock,
            'action': selected_action,
            'amount': selected_amount,
            'snapshot': prices  # <--- The chart reads this!
        })
        print(f"Success: {message}")

    update_in_transaction(transaction, market_ref)

if __name__ == "__main__":
    roll_dice()