import os
import json
import time
from dotenv import load_dotenv
from slack_bolt import App

load_dotenv()

app = App(
    token=os.environ.get("SLACK_BOT_TOKEN"),
    signing_secret=os.environ.get("SLACK_SIGNING_SECRET")
)

CHANNEL_NAME = "all-vulcan-slack"
STATE_FILE = "agent_state.json"

def load_assets(file_path="assets.json"):
    try:
        with open(file_path, "r") as file:
            return json.load(file)
    except FileNotFoundError:
        return []

def init_state_file(asset_id):
    """Initializes a pending state for the asset before pinging Slack."""
    try:
        with open(STATE_FILE, "w") as f:
            json.dump({"asset_id": asset_id, "decision": "pending"}, f)
    except Exception as e:
        print(f"Error initializing state: {e}")

def wait_for_user_decision(asset_id, timeout=120):
    """Blocks execution and polls the state file until the user approves/rejects."""
    print(f"⏳ Agent entering sleep-lock. Waiting for your Slack input for {asset_id}...")
    start_time = time.time()
    
    while time.time() - start_time < timeout:
        try:
            if os.path.exists(STATE_FILE):
                with open(STATE_FILE, "r") as f:
                    state = json.load(f)
                
                if state.get("asset_id") == asset_id and state.get("decision") != "pending":
                    return state.get("decision")
        except Exception:
            pass # Handle brief file read locks
        
        time.sleep(2) # Poll every 2 seconds
        
    return "timeout"

def send_slack_approval_request(company, asset_id, bugs, days):
    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": "🚨 Critical Security Action Required", "emoji": True}
        },
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"*Company:* {company}\n*Asset ID:* `{asset_id}`\n*Critical Bugs:* `{bugs}`\n*SLA Days Left:* `{days}` days"}
        },
        {
            "type": "actions",
            "block_id": f"action_block_{asset_id}",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "Approve"},
                    "style": "primary",
                    "value": f"{company}|{asset_id}|approved",
                    "action_id": "approve_action"
                },
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "Reject"},
                    "style": "danger",
                    "value": f"{company}|{asset_id}|rejected",
                    "action_id": "reject_action"
                }
            ]
        }
    ]

    try:
        app.client.chat_postMessage(channel=CHANNEL_NAME, text=f"Alert for {company}", blocks=blocks)
    except Exception as e:
        print(f"❌ Failed to send message: {e}")

def evaluate_and_orchestrate():
    assets = load_assets()
    
    for asset in assets:
        company = asset.get("company_name")
        asset_id = asset.get("asset_id")
        bugs = asset.get("critical_bugs", 0)
        days = asset.get("days_left")
        
        print(f"\nChecking {company} -> {bugs} critical bugs.")
        
        if bugs > 5:
            # 1. Initialize state tracking
            init_state_file(asset_id)
            
            # 2. Dispatch message
            send_slack_approval_request(company, asset_id, bugs, days)
            
            # 3. BLOCK AND WAIT here until listener updates the state file
            decision = wait_for_user_decision(asset_id)
            
            # 4. Process final terminal execution line item based on choice
            if decision == "approved":
                print(f"🚀 [AGENT ACTION COMPLETED]: Action for {company} WAS APPROVED! Proceeding with auto-mitigation pipeline.")
            elif decision == "rejected":
                print(f"🛑 [AGENT ACTION COMPLETED]: Action for {company} WAS REJECTED! Aborting control deployment.")
            else:
                print(f"⏰ [AGENT ACTION TIMEOUT]: No response received for {company}. Escalate to engineering lead.")
        else:
            print(f"✅ {company} is safe. No action needed.")

if __name__ == "__main__":
    evaluate_and_orchestrate()