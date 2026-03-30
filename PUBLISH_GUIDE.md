# Publishing to Posit Connect from Positron

## Initial Setup

1. Open this folder in Positron as a project
2. Create a virtual environment and install dependencies:
   ```
   python -m venv .venv
   source .venv/bin/activate   # macOS/Linux
   pip install -r requirements.txt
   ```
3. Select the `.venv` interpreter in Positron (bottom status bar)

## First Publish

1. Open `app.py` in Positron
2. Click the **Publish** button (cloud icon) in the top-right of the editor, or use the Command Palette → "Posit: Publish to Connect"
3. Select **Posit Connect** as the destination
4. Enter your Connect server URL if prompted (e.g., `https://pub.current.posit.team/`)
5. Authenticate with your credentials or API key
6. Choose **New content** → give it a title like "Sales Forecast"
7. Click **Publish** — Positron bundles the project and deploys it

## Populating the Bundles Tab (Multiple Versions)

To show many bundle versions in Connect's Bundles tab, re-publish several times with small changes. Here's a quick way to generate 5–10 versions:

### Method 1: Small Code Tweaks (Recommended)

Make a trivial change before each publish. For example, bump a comment version number at the top of `app.py`:

```python
# Version: 1.0  →  # Version: 1.1  →  # Version: 1.2 ...
```

Then hit the Publish button again each time. Each publish creates a new bundle.

### Method 2: Script with rsconnect-python CLI

Install the CLI tool and publish repeatedly:

```bash
pip install rsconnect-python

# Configure your server (one-time)
rsconnect add \
  --api-key YOUR_API_KEY \
  --server https://pub.current.posit.team/ \
  --name posit-connect

# Publish the first time to get a content GUID
rsconnect deploy shiny . --name posit-connect --title "Sales Forecast"
```

Then run a loop to create multiple bundles:

```bash
for i in $(seq 2 10); do
  # Add a version comment so each bundle differs
  sed -i "1s/.*/# Bundle version: $i/" app.py
  rsconnect deploy shiny . \
    --name posit-connect \
    --title "Sales Forecast" \
    --update
  echo "Published bundle version $i"
  sleep 2
done

# Restore the original first line
sed -i '1s/.*/import numpy as np/' app.py
```

Each iteration creates a distinct bundle visible in the **Bundles** tab on Connect.

### Method 3: Via Connect API Directly

```bash
SERVER="https://pub.current.posit.team"
API_KEY="YOUR_API_KEY"
CONTENT_GUID="your-content-guid-here"

for i in $(seq 1 10); do
  # Create a tar.gz bundle
  sed -i "1s/.*/# Bundle version: $i/" app.py
  tar czf bundle.tar.gz app.py requirements.txt

  # Upload bundle
  BUNDLE_ID=$(curl -s -X POST \
    "$SERVER/__api__/v1/content/$CONTENT_GUID/bundles" \
    -H "Authorization: Key $API_KEY" \
    -H "Content-Type: application/gzip" \
    --data-binary @bundle.tar.gz | python -c "import sys,json; print(json.load(sys.stdin)['id'])")

  # Deploy that bundle
  curl -s -X POST \
    "$SERVER/__api__/v1/content/$CONTENT_GUID/deploy" \
    -H "Authorization: Key $API_KEY" \
    -H "Content-Type: application/json" \
    -d "{\"bundle_id\": \"$BUNDLE_ID\"}"

  echo "Deployed bundle $i (ID: $BUNDLE_ID)"
  sleep 5
done

# Restore the original first line
sed -i '1s/.*/import numpy as np/' app.py
rm bundle.tar.gz
```

## Verifying Bundles

After publishing multiple times, go to your content on Connect → Settings gear icon → **Bundles** tab. You should see a list of all deployed bundle versions with timestamps.
