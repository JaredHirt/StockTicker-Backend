import firebase_admin
from firebase_admin import credentials, firestore
import os
import json

# 1. Initialize Connection (Same method as your market script)
# If running locally, you might need to point to your .json key file directly
# e.g., cred = credentials.Certificate('service-account.json')

key_content = os.environ.get('FIREBASE_CREDENTIALS')
if key_content:
    cred_dict = json.loads(key_content)
    cred = credentials.Certificate(cred_dict)
else:
    # FALLBACK: Look for local file if env var is missing (for local testing)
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

def reset_all_users():
    print("⚠️  STARTING GLOBAL RESET...")
    print("    - Cash set to $5,000")
    # print("    - All stocks set to 0") # Implied by resetting the object
    print("    - Bailout cooldowns removed")
    
    users_ref = db.collection('users')
    batch = db.batch()
    count = 0
    
    # Get all users
    docs = users_ref.stream()
    
    for doc in docs:
        user_ref = users_ref.document(doc.id)
        
        # The Reset Packet
        reset_data = {
            'cash': 5000,
            'stocks': {
                'Gold': 0, 'Silver': 0, 'Oil': 0, 
                'Bonds': 0, 'Industrial': 0, 'Grain': 0
            },
            'lastBankruptcy': firestore.DELETE_FIELD # Removes the cooldown timer
        }
        
        batch.update(user_ref, reset_data)
        count += 1
        
        # Firestore Batches are limited to 500 ops. Commit if we hit that.
        if count % 400 == 0:
            batch.commit()
            batch = db.batch()
            print(f"    ... processed {count} users so far.")

    # Commit remaining
    if count > 0:
        batch.commit()
        print(f"✅ SUCCESS: Reset {count} players to starting values.")
    else:
        print("ℹ️  No users found to reset.")

if __name__ == "__main__":
    confirm = input("Are you SURE you want to wipe everyone's progress? Type 'RESET' to confirm: ")
    if confirm == "RESET":
        reset_all_users()
    else:
        print("❌ Cancelled.")