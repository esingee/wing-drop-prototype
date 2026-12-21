# Wing Drop prototype

**Hosted on:** Render (free plan), service `wing-drop-prototype`, deployed from this repo's `main` branch via `render.yaml` and the `Dockerfile`.
Live URL: `https://wing-drop-prototype.onrender.com` (confirm in the Render dashboard; Render adds a suffix if the name was taken).
It sleeps after ~15 minutes idle, so open it a couple of minutes before a demo. Manage it at https://dashboard.render.com.

> Everything below is also on the **Guide** page inside the app (`/guide`, linked from the ops view, demo panel and student home), for people who never open this repo.


Short delivery windows ("drops") for a hostel: everyone orders their own food, nobody pays a
small-order fee or meets a minimum, and Swiggy delivers the orders together.
Student-case prototype for Swiggy "Food for Thought 2.0". **No real order is ever placed.**

## Run

Needs Python 3.11+ with [uv](https://docs.astral.sh/uv/) and Node 20+.

```bash
make setup
```

```bash
make dev
```

| Page | URL |
| --- | --- |
| Start here (guide) | http://localhost:5173/ |
| Student app | http://localhost:5173/app |
| Demo control panel | http://localhost:5173/demo |
| Ops view ("What Swiggy would build") | http://localhost:5173/ops |

It starts in **fixture mode** (no network). Tests: `make test`, `make lint`, and `make e2e`
(runs the whole demo script in your installed Google Chrome).

Or run it in the background: `scripts/wingdrop.sh up`, `down`, `status` or `logs`.

## Demo script (3–4 minutes)

Open the student app, demo panel and ops view in three windows. Press **Reset demo** first.

1. **Problem:** ops view, H12 forecast peaking at dinner and late night. Survey (43 responses,
   22 hostel residents): 65% gave up an order over small-order fees, 50% over the minimum.
2. **Drop opens:** demo panel, **Jump to 10:28 pm Thu**. The student home shows the banner and countdown.
3. **Solo order:** tap the banner, pick a restaurant, add one item under ₹149, view cart
   (minimum waived, ₹0 small-order fee), pay, track.
4. **Friends:** home, **Order with friends**, open the invite link in a new tab (any phone number
   and OTP). Press **Friends join** in the demo panel.
5. **Behind the scenes:** **Auto-fill 7 orders**; the economics panel passes; **Close drop now**;
   orders batch onto riders.
6. **Delivery:** set **60×**; tracking reaches Delivered; open the savings card.
7. **Honesty:** the "Real vs simulated" panel and the MCP call log.

The window is 10 simulated minutes, so at 1× do steps 3–5 within 10 minutes.

## Live mode

1. In the demo panel press **Sign in to Swiggy** (phone + OTP on Swiggy's page).
2. Switch to **Live**, pick your address and confirm it.
3. **Live mode edits your real Swiggy cart.** Use **Reset my Swiggy cart** afterwards. In live
   mode a simulated payment does not empty the cart.
4. Optional: `make fixtures` lists your address IDs; `make fixtures ADDRESS_ID=<id>` records
   redacted responses to `backend/fixtures/recorded.json`, which fixture mode then uses.
   Read the file before sharing it.

### Checked against real Swiggy

- Sign-in works with the redirect URI `http://localhost:8000/auth/callback`.
- Addresses, restaurant search (with photos), menus and reading the cart work live.
- Cart field names (`variants`, `variantsV2`, `addons`) match the tool schema saved at sign-in in
  `backend/.secrets/tools.json`.
- The client keeps one MCP session open, as Swiggy asks. Opening a connection per call got the
  account throttled once.

### Not yet verified

- **Changing the real cart.** The docs do not say whether `cartItems` is the whole cart or a change.
  The app sends the whole intended cart and re-reads it. Check once with a single cheap item in the
  Swiggy app, then use **Reset my Swiggy cart**.
- Items with variants or add-ons added to the real cart.
- If an add succeeds but the cart reads back empty, suspect the cart response nesting
  (`mapping.cart`).

## Hosting a public copy

`WINGDROP_HOSTED=1` builds the public copy: one private demo per visitor (cookie), so people cannot disturb
each other, and a friend's invite link opens the host's demo as a guest (group, drop and menus only).
One process serves the API and the built web app.

- **Default:** invented sample restaurants; the live Swiggy client does not exist.
- **With `WINGDROP_HOSTED_SIGNIN=1`** (set in `render.yaml`): a visitor can sign in to their *own* Swiggy account
  from the demo panel. Their token lives in memory for their demo only (never on disk, never shared, dropped when
  the demo is evicted or they press Forget sign-in). The site reads their addresses, restaurants and menus;
  **the cart stays simulated**, so no visitor's real Swiggy cart is ever changed and no order is placed.
- The OAuth return address is `WINGDROP_PUBLIC_URL` + `/auth/callback` (Render also provides `RENDER_EXTERNAL_URL`).
  Swiggy accepts it through dynamic client registration. Tell builders@swiggy.in if you expect many visitors.
- `Dockerfile` + `render.yaml` deploy to Render, Fly or any container host. The image has not been built here
  (no Docker daemon); its steps were reproduced by hand on Python 3.13.
- A free tier that sleeps loses the in-memory demos and sign-ins; visitors just start again.
- `backend/fixtures/recorded.json` (real restaurant data) is git-ignored and never in the image.
- Tests: `E2E_HOSTED=1 npx playwright test` runs the full demo script against the hosted build.

## Real vs simulated

| Part | Real (Swiggy Food MCP) | Simulated |
| --- | --- | --- |
| Restaurants | `search_restaurants` | Which 2–3 are in the drop, kitchen load, route positions |
| Menus, variants, add-ons | `get_restaurant_menu`, `search_menu` | |
| Cart | `update_food_cart`, `get_food_cart` | Fee-waiver lines, restaurant minimum |
| Payment | `get_payment_options` | The payment itself |
| Order, tracking | never called | Order ID, rider, ETA |
| Drop, forecast, batching | not in MCP | All of it |
| Friends | only your cart is real | Personas, OTP sign-in |

The adapter allows only the tools in `backend/app/swiggy/base.py`; anything else raises before a
request is sent. Tokens stay in `backend/.secrets/` (git-ignored).

## Where the live docs differ from the original spec

- `search_restaurants` requires a `query`, so three are run and merged.
- No coordinates are returned, so distance between restaurants is simulated.
- `search_menu` scopes with `restaurantIdOfAddedItem`.
- Cart responses have no minimum-order or small-order-fee field; those are illustrative.

## Known limits of the model

- **Waiting time:** the batch ETA is within 3 minutes of a solo order counted from the *last*
  order in the batch. Someone who ordered early in the 10-minute window waits longer. The ops view
  shows that extra wait; be ready for the question.
- `C`, `B`, fees, thresholds, history and forecast are all illustrative.
- Without `backend/fixtures/recorded.json` the fixtures are invented sample data, labelled as such.
  `make fixtures ADDRESS_ID=<id>` replaces them with redacted real responses.
- The invite link and QR code use `localhost`, so they open on this computer only.
