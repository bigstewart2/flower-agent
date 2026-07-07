# Flower Agent

A small daily agent that emails someone a "flower of the day." Each morning it asks Claude to pick a flower it hasn't sent before, writes a short warm note and a real botanical fun fact, pulls a matching photo from Unsplash, and sends the whole thing as an HTML email over Gmail. Designed to run unattended on a cron schedule.

I originally built this as a personal project (a daily flower for someone I love); this is a genericized version that shows the engineering.

## How it works

It's a minimal example of the Anthropic **tool-use / agent loop**. Three tools are defined — `pick_flower`, `fetch_flower_photo`, and `send_email` — and the model drives the whole task itself:

1. **Pick** a flower, rejecting any already in the used-list (so it never repeats).
2. **Fetch** a photo, searching Unsplash by botanical name first for accuracy, then falling back to common name.
3. **Compose and send** an HTML email, with a rotating greeting line chosen least-recently-used so openers don't repeat either.

State (which flowers and greetings have been used) persists in a small JSON file between runs.

## Run

```bash
python3 flower_agent.py
```

### Configuration (environment variables)

| Variable | Required | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | ✅ | Claude API access |
| `UNSPLASH_ACCESS_KEY` | ✅ | Photo search |
| `GMAIL_ADDRESS` | ✅ | Sending account |
| `GMAIL_APP_PASSWORD` | ✅ | Gmail app password (not your login password) |
| `RECIPIENT_EMAIL` | | Who receives the email |
| `RECIPIENT_NAME` | | Name used in the prompt |
| `SENDER_NAME` | | Signature on the email |
| `BCC_EMAIL` | | Optional bcc copy |

No secrets are stored in the repo — everything sensitive is read from the environment.

## Files

- `flower_agent.py` — the entire agent: tool definitions, tool implementations, and the model loop.
- `used_flowers.json` — created on first run; tracks flowers and greetings already used.
