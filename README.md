# Wing Drop prototype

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
| Student app | http://localhost:5173/ |
| Demo control panel | http://localhost:5173/demo |
| Ops view ("What Swiggy would build") | http://localhost:5173/ops |

It starts in **fixture mode** (no network). Tests: `make test`, `make lint`, and `make e2e`
(runs the whole demo script in your installed Google Chrome).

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

### Not yet verified against real Swiggy

Live mode has only been tested against a local stand-in MCP server. On the first live run check:

- sign-in accepts the redirect URI `http://localhost:8000/auth/callback` (if not, email builders@swiggy.in);
- adding a plain item changes the cart once, by the right quantity (the docs do not say whether
  `cartItems` is the full cart or a change);
- an item with variants or add-ons adds correctly. Field names are undocumented: compare
  `cart_line_args` in `backend/app/swiggy/mapping.py` with `backend/.secrets/tools.json`,
  which is written at sign-in.
- If an add succeeds but the cart reads back empty, suspect the cart response nesting
  (`mapping.cart`) or the one-MCP-session-per-call design (`live.py`).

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
- The fixture restaurants are invented sample data and labelled as such.
- The invite link and QR code use `localhost`, so they open on this computer only.
