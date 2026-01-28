import firebase_admin
from firebase_admin import credentials, firestore
import os
import json

# 1. Initialize Connection
key_content = os.environ.get('FIREBASE_CREDENTIALS')
if key_content:
    cred_dict = json.loads(key_content)
    cred = credentials.Certificate(cred_dict)
else:
    try:
        cred = credentials.Certificate('firebase_key.json') 
    except:
        print("❌ Error: Could not find FIREBASE_CREDENTIALS env var or firebase_key.json")
        exit()

try:
    firebase_admin.get_app()
except ValueError:
    firebase_admin.initialize_app(cred)

db = firestore.client()

def hard_reset():
    print("⚠️  STARTING GLOBAL HARD RESET...")
    batch = db.batch()
    batch_count = 0

    # --- STEP 1: RESET USERS ---
    print("    1. Resetting Users (Cash $5000, Stocks 0)...")
    users_ref = db.collection('users')
    for doc in users_ref.stream():
        user_ref = users_ref.document(doc.id)
        reset_data = {
            'cash': 5000,
            'stocks': {'Gold': 0, 'Silver': 0, 'Oil': 0, 'Bonds': 0, 'Industrial': 0, 'Grain': 0},
            'lastBankruptcy': firestore.DELETE_FIELD
        }
        batch.update(user_ref, reset_data)
        batch_count += 1
        
        if batch_count >= 400:
            batch.commit()
            batch = db.batch()
            batch_count = 0

    # --- STEP 2: RESET MARKET PRICES ---
    print("    2. Resetting Market Prices to 100...")
    market_ref = db.collection('game_state').document('current_market')
    # We use 'set' to overwrite everything cleanly
    batch.set(market_ref, {
        'Gold': 100, 'Silver': 100, 'Oil': 100, 
        'Bonds': 100, 'Industrial': 100, 'Grain': 100
    })
    batch_count += 1

    # --- STEP 3: WIPE HISTORY (Fixes Chart) ---
    print("    3. Deleting History Logs...")
    history_ref = db.collection('history')
    for doc in history_ref.stream():
        batch.delete(doc.reference)
        batch_count += 1
        if batch_count >= 400:
            batch.commit()
            batch = db.batch()
            batch_count = 0

    # Final Commit
    if batch_count > 0:
        batch.commit()

    print("✅ SUCCESS: The game has been completely reset.")

if __name__ == "__main__":
    # If running manually, require confirmation
    if 'FIREBASE_CREDENTIALS' not in os.environ:
        confirm = input("⚠️  WARNING: This will wipe ALL data. Type 'RESET' to confirm: ")
        if confirm == "RESET":
            hard_reset()
        else:
            print("❌ Cancelled.")
    else:
        # If running in GitHub Actions, just run it
        hard_reset()