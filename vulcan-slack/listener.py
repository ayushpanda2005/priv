import os
import json
from dotenv import load_dotenv
from slack_bolt import App
from slack_bolt.adapter.fastapi import SlackRequestHandler
from fastapi import FastAPI, Request

load_dotenv()

app = App(
    token=os.environ.get("SLACK_BOT_TOKEN"),
    signing_secret=os.environ.get("SLACK_SIGNING_SECRET")
)
app_handler = SlackRequestHandler(app)
api = FastAPI()

STATE_FILE = "agent_state.json"

def update_agent_state(asset_id, decision):
    """Writes the user's decision to the shared state file."""
    with open(STATE_FILE, "w") as f:
        json.dump({"asset_id": asset_id, "decision": decision}, f)

@app.action("approve_action")
def handle_approve(ack, body):
    ack()
    action_value = body["actions"][0]["value"]
    company, asset_id, status = action_value.split("|")
    
    update_agent_state(asset_id, "approved")
    print(f"↳ Handled webhook payload: Approved {company}")

@app.action("reject_action")
def handle_reject(ack, body):
    ack()
    action_value = body["actions"][0]["value"]
    company, asset_id, status = action_value.split("|")
    
    update_agent_state(asset_id, "rejected")
    print(f"↳ Handled webhook payload: Rejected {company}")

@api.post("/slack/events")
async def slack_events_endpoint(req: Request):
    return await app_handler.handle(req)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(api, host="0.0.0.0", port=3000)