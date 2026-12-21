// Records a captioned walkthrough of a running Wing Drop site as video.
//   node scripts/record-demo.mjs https://wing-drop-prototype.onrender.com out-dir [live-evidence.png,more.png]
import { chromium } from '@playwright/test'

const base = process.argv[2] ?? 'http://localhost:8790'
const out = process.argv[3] ?? 'recording'
const browser = await chromium.launch({ channel: 'chrome' })
const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, recordVideo: { dir: out, size: { width: 1280, height: 800 } } })
await context.addInitScript(() => {
  const draw = () => {
    let box = document.getElementById('cap')
    if (!box) {
      box = document.createElement('div')
      box.id = 'cap'
      box.style.cssText = 'position:fixed;left:16px;bottom:46px;z-index:99999;max-width:400px;background:rgba(2,6,12,.88);color:#fff;font:600 17px/1.35 system-ui,sans-serif;padding:10px 14px;border-radius:12px;pointer-events:none'
      document.documentElement.appendChild(box)
    }
    box.textContent = sessionStorage.getItem('cap') || ''
    box.style.display = box.textContent ? 'block' : 'none'
  }
  addEventListener('DOMContentLoaded', draw)
  setInterval(draw, 300)
})
const page = await context.newPage()
const say = async (text, ms = 3200) => { await page.evaluate((t) => sessionStorage.setItem('cap', t), text).catch(() => {}); await page.waitForTimeout(ms) }
const go = async (path) => { await page.goto(base + path); await page.waitForLoadState('networkidle').catch(() => {}) }

// 1. Landing guide
await go('/')
await say('Wing Drop: a student prototype of a Swiggy feature for hostels. Not affiliated with Swiggy.', 4500)
await page.mouse.wheel(0, 500); await say('The guide explains the three parts: student app, ops view and demo panel.', 4000)
await page.mouse.wheel(0, 700); await say('It also states what is real and what is simulated.', 3500)

// 2. Demo panel and sign-in
await go('/demo')
await page.getByRole('button', { name: 'Reset demo' }).click()
await say('Demo panel: controls for the demo. Data source: sample data by default.', 4000)
await say('Visitors can optionally sign in with their own Swiggy account (OAuth 2.1 with PKCE).', 4500)
await say('Sign in to Swiggy opens Swiggy\u2019s own OAuth page. Credentials are entered only on Swiggy.', 4500)
await say('OAuth redirect URI for this site: https://wing-drop-prototype.onrender.com/auth/callback', 4500)

// Evidence from the live Swiggy MCP, captured earlier on localhost
const shots = (process.argv[4] ?? '').split(',').filter(Boolean)
const notes = ['Captured on localhost with the live Swiggy Food MCP: real menu, photos and prices, tagged \u201cLive from Swiggy\u201d.',
  'Same session: the cart shows Swiggy\u2019s own offer price (\u20b919 against \u20b939 on the menu). The app never places an order.']
for (const [i, file] of shots.entries()) {
  const data = (await import('node:fs')).readFileSync(file).toString('base64')
  await page.evaluate((d) => {
    const v = document.createElement('div'); v.id = 'ev'
    v.style.cssText = 'position:fixed;inset:0;z-index:99990;background:#111;display:flex;align-items:center;justify-content:center'
    v.innerHTML = `<img style="max-width:92%;max-height:92%;border-radius:12px" src="data:image/png;base64,${d}">`
    document.body.appendChild(v)
  }, data)
  await say(notes[i] ?? 'Live Swiggy MCP evidence from localhost.', 6500)
  await page.evaluate(() => document.getElementById('ev')?.remove())
}

// 3. Student app on sample data
await go('/demo')
await page.getByRole('button', { name: 'Jump to 10:28 pm Thu' }).click()
await say('Simulated clock jumps to a busy hour: a hostel drop opens.', 3500)
await go('/app')
await say('Student app: the H12 drop banner shows no minimum order and no small-order fee.', 4500)
await page.getByTestId('drop-banner').click()
await say('Restaurants chosen for the drop, with kitchen load and distance.', 3500)
await page.getByRole('link', { name: /Midnight Rolls/ }).click()
await say('Menu. Data is tagged: sample here, \u201cLive from Swiggy\u201d after sign-in.', 3500)
await page.getByRole('button', { name: 'Add Paneer Kathi Roll' }).click()
await say('Adding to cart. After sign-in the cart is simulated and never touches the real Swiggy cart.', 4500)
await page.getByRole('link', { name: /View cart/ }).click()
await say('Cart: \u20b90 small-order fee, saved by ordering with the drop.', 4000)
await page.getByRole('link', { name: /Proceed to pay/ }).click()
await page.getByRole('button', { name: /^Pay \u20b9/ }).click()
await say('Payment is simulated. No order is ever placed with Swiggy and no money moves.', 4500)
await page.getByRole('link', { name: 'Track order' }).click()
await say('Tracking: the order is delivered together with the hostel\u2019s other drop orders.', 4000)

// 4. Ops view call log
await go('/ops')
await page.mouse.wheel(0, 700)
await say('Ops view: every call to Swiggy is logged. Only read tools and a simulated cart; no order tools.', 6000)
await say('Tool allowlist in code: addresses, restaurants, menus, cart, coupons, payment options.', 4500)
await context.close(); await browser.close()
console.log('saved in', out)
