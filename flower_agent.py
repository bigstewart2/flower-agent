"""
Flower of the Day Agent
Every day at 9am, picks a unique flower (never repeats), fetches a photo, and emails it to a recipient.
"""

import anthropic
import requests
import json
import smtplib
import os
import random
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

# ── Config ────────────────────────────────────────────────────────────────────
ANTHROPIC_API_KEY = os.environ["ANTHROPIC_API_KEY"]
UNSPLASH_ACCESS_KEY = os.environ["UNSPLASH_ACCESS_KEY"]
GMAIL_ADDRESS = os.environ["GMAIL_ADDRESS"]
GMAIL_APP_PASSWORD = os.environ["GMAIL_APP_PASSWORD"]
RECIPIENT_EMAIL = os.environ.get("RECIPIENT_EMAIL", "recipient@example.com")
BCC_EMAIL = os.environ.get("BCC_EMAIL", "")
RECIPIENT_NAME = os.environ.get("RECIPIENT_NAME", "the recipient")
SENDER_NAME = os.environ.get("SENDER_NAME", "A friend")
USED_FLOWERS_FILE = os.path.join(os.path.dirname(__file__), "used_flowers.json")

OPENERS = [
    # Rotating greeting lines. Personalize these to your recipient.
    "Here is your flower of the day.",
    "A little botanical pick-me-up for your inbox.",
    "Today's flower, picked just for you.",
    "No occasion, no reason — just a flower.",
    "Your daily dose of something that grows.",
]

# ── Load / save used flowers ──────────────────────────────────────────────────
def load_used_flowers():
    if os.path.exists(USED_FLOWERS_FILE):
        with open(USED_FLOWERS_FILE) as f:
            return json.load(f)
    return {"flowers": [], "opener_index": 0}

def save_used_flower(flower_name, used_opener):
    data = load_used_flowers()
    data["flowers"].append(flower_name.lower())
    used_openers = data.get("used_openers", [])
    if used_opener in used_openers:
        used_openers.remove(used_opener)  # move to back so it's the least-recently-used
    used_openers.append(used_opener)
    data["used_openers"] = used_openers
    with open(USED_FLOWERS_FILE, "w") as f:
        json.dump(data, f)

def get_opener():
    data = load_used_flowers()
    used_openers = data.get("used_openers", [])
    remaining = [o for o in OPENERS if o not in used_openers]
    if remaining:
        opener = random.choice(remaining)
    else:
        # Every opener has been used at least once — reuse the least-recently-used one.
        opener = used_openers[0]
    return opener, opener

# ── Tools ─────────────────────────────────────────────────────────────────────
tools = [
    {
        "name": "pick_flower",
        "description": "Pick a flower of the day. Must not be from the already-used list.",
        "input_schema": {
            "type": "object",
            "properties": {
                "flower_name": {
                    "type": "string",
                    "description": "The common name of the flower, e.g. 'ranunculus', 'peony', 'lavender'"
                },
                "botanical_name": {
                    "type": "string",
                    "description": "The scientific/botanical name of the flower, e.g. 'Ranunculus asiaticus', 'Paeonia lactiflora', 'Lavandula angustifolia'. Used for accurate photo search."
                },
                "playful_message": {
                    "type": "string",
                    "description": (
                        "A warm, genuine 1-2 sentence message connecting the flower to the recipient. "
                        "Not a joke with a punchline — more like a sweet observation with a light touch. "
                        "Example: 'Sunflowers turn to face the sun all day — which is basically what I do when you walk into the room.' "
                        "Vary the angle each day. Do NOT include 'I love you' — that gets added automatically."
                    )
                },
                "fun_fact": {
                    "type": "string",
                    "description": (
                        "A real, specific, verifiable fact about the flower. "
                        "Examples of good facts: 'Peonies can live for over 100 years with proper care.' "
                        "'Tulip bulbs were once worth more than gold during Dutch Tulip Mania in the 1630s.' "
                        "Do NOT write vague observations like 'this flower is beautiful' or 'known for being showy.' "
                        "It must be something the recipient could google and confirm. Keep it to 1-2 sentences."
                    )
                }
            },
            "required": ["flower_name", "botanical_name", "playful_message", "fun_fact"]
        }
    },
    {
        "name": "fetch_flower_photo",
        "description": "Fetch a photo of a flower from Unsplash using both common and botanical name for accuracy.",
        "input_schema": {
            "type": "object",
            "properties": {
                "flower_name": {"type": "string"},
                "botanical_name": {"type": "string"}
            },
            "required": ["flower_name", "botanical_name"]
        }
    },
    {
        "name": "send_email",
        "description": "Send the flower email to the recipient.",
        "input_schema": {
            "type": "object",
            "properties": {
                "flower_name": {"type": "string"},
                "playful_message": {"type": "string"},
                "fun_fact": {"type": "string"},
                "photo_url": {"type": "string"}
            },
            "required": ["flower_name", "playful_message", "fun_fact", "photo_url"]
        }
    }
]

def run_tool(tool_name, tool_input):
    if tool_name == "pick_flower":
        used = load_used_flowers()["flowers"]
        flower = tool_input["flower_name"].lower()
        if flower in used:
            return {"error": f"'{flower}' was already used. Pick a different flower."}
        return {
            "flower_name": flower,
            "playful_message": tool_input["playful_message"],
            "fun_fact": tool_input["fun_fact"],
            "status": "approved"
        }

    elif tool_name == "fetch_flower_photo":
        flower = tool_input["flower_name"]
        botanical = tool_input.get("botanical_name", "")
        # Search with botanical name first for precision, fall back to common name
        query = f"{botanical} {flower}" if botanical else flower
        url = "https://api.unsplash.com/search/photos"
        params = {
            "query": query,
            "orientation": "portrait",
            "order_by": "relevant",
            "per_page": 3,
            "client_id": UNSPLASH_ACCESS_KEY
        }
        response = requests.get(url, params=params)
        data = response.json()
        results = data.get("results", [])
        if not results:
            # Fall back to common name only
            params["query"] = flower
            response = requests.get(url, params=params)
            results = response.json().get("results", [])
        if not results:
            return {"error": "No photo found"}
        photo_url = results[0]["urls"]["regular"]
        print(f"  Photo found: {photo_url[:60]}...")
        return {"photo_url": photo_url}

    elif tool_name == "send_email":
        flower = tool_input["flower_name"].title()
        playful_message = tool_input["playful_message"]
        fun_fact = tool_input["fun_fact"]
        photo_url = tool_input["photo_url"]

        opener, used_opener = get_opener()

        html = f"""
        <html><body style="font-family: Georgia, serif; max-width: 580px; margin: auto; color: #222; line-height: 1.6;">
            <p>{opener}</p>
            <p>{playful_message}</p>
            <p>Fun fact: {fun_fact}</p>
            <p>I hope you're having a great day.</p>
            <p>Warmly,<br/>{SENDER_NAME}</p>
            <br/>
            <img src="{photo_url}" style="width: 100%; border-radius: 12px;" />
        </body></html>
        """

        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"Your flower of the day 🌸"
        msg["From"] = GMAIL_ADDRESS
        msg["To"] = RECIPIENT_EMAIL
        msg.attach(MIMEText(html, "html"))

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
            recipients = [RECIPIENT_EMAIL] + ([BCC_EMAIL] if BCC_EMAIL else [])
            server.sendmail(GMAIL_ADDRESS, recipients, msg.as_string())

        # Save flower and advance opener index
        save_used_flower(tool_input["flower_name"], used_opener)

        print(f"  Email sent! Flower logged: {tool_input['flower_name']}")
        return {"status": "sent"}


def run_flower_agent():
    print("\n🌸 Flower Agent running...\n")

    used = load_used_flowers()["flowers"]
    used_list = ", ".join(used) if used else "none yet"

    messages = [
        {
            "role": "user",
            "content": (
                f"It's time for the daily flower email to {RECIPIENT_NAME}.\n\n"
                f"Flowers already used (DO NOT repeat these): {used_list}\n\n"
                f"Pick a brand new flower that hasn't been used. "
                f"Write a playful, warm message about the flower — vary the tone and angle each day. "
                f"Then fetch a photo and send the email."
            )
        }
    ]

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    while True:
        response = client.messages.create(
            model="claude-haiku-4-5",
            max_tokens=1024,
            tools=tools,
            messages=messages
        )

        if response.stop_reason == "tool_use":
            messages.append({"role": "assistant", "content": response.content})

            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    print(f"  Agent: {block.name}({json.dumps(block.input)[:80]}...)")
                    result = run_tool(block.name, block.input)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result)
                    })

            messages.append({"role": "user", "content": tool_results})

        else:
            for block in response.content:
                if hasattr(block, "text"):
                    print(f"\nDone: {block.text}")
            break


if __name__ == "__main__":
    run_flower_agent()
