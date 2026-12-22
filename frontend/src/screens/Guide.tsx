import { Link } from 'react-router-dom'
import { useAppState } from '../api/client'
import { DeskNav } from '../ops/OpsView'

const Section = ({ title, children }: { title: string; children: React.ReactNode }) => (
  <section className="card space-y-2 text-sm leading-relaxed"><h2 className="text-base font-extrabold">{title}</h2>{children}</section>
)

export function Guide() {
  const { data } = useAppState()
  const hosted = data?.swiggy.hosted
  return (
    <div className="mx-auto max-w-3xl space-y-4 p-6">
      <header className="flex items-end justify-between pr-28"><h1 className="text-2xl font-black">Guide</h1><DeskNav /></header>

      <div className="grid gap-2 sm:grid-cols-3">
        <Link className="btn block text-center" to="/app">Launch student app</Link>
        <Link className="btn-ghost block text-center" to="/demo">Open demo panel</Link>
        <Link className="btn-ghost block text-center" to="/ops">Open ops view</Link>
      </div>

      <p className="card border-l-4 border-brand text-sm font-bold">
        Start here: open the <Link className="text-brand underline" to="/demo">demo panel</Link> and simulate a drop
        (press <span className="whitespace-nowrap">Jump to 10:28 pm Thu</span>) before you check the student app.
      </p>

      <Section title="What this is">
        <p><b>Wing Drop</b> is a prototype of a Swiggy feature for hostels. At the hours when a hostel usually orders late-night food,
          Swiggy opens a short <b>drop</b>. Everyone who orders in that window is delivered together to the hostel entrance by one rider,
          so the small-order fee is waived and the delivery fee is lower.</p>
        <p>It is a student prototype, not affiliated with Swiggy. Payments, riders, fees and the economics are <b>simulated</b>.
          {hosted ? ' By default this site uses invented sample restaurants. You can optionally sign in to your own Swiggy account to see real ones.' : ' Restaurants and menus can come from the real Swiggy Food MCP in live mode.'}</p>
      </Section>

      <Section title="The three parts">
        <p><Link className="font-bold text-brand underline" to="/app" target="_blank">Student app</Link> · what a student sees: the Swiggy-style
          home, the drop, ordering, paying (simulated), tracking and inviting friends. It is made for a phone-sized screen.</p>
        <p><Link className="font-bold text-brand underline" to="/ops">Ops view</Link> · what Swiggy would see: the forecast for the hostel,
          the live drop, whether the drop makes money for Swiggy, how orders are grouped onto riders, and a log of every call made to Swiggy.</p>
        <p><Link className="font-bold text-brand underline" to="/demo">Demo panel</Link> · the remote control for the demo: jump the clock,
          open or close a drop, add orders, make friends join, edit the cost assumptions and reset everything.</p>
        <p>Open the student app and the demo panel in two tabs of the same browser. They share one demo, and anything you do in one shows up in the other.</p>
      </Section>

      <Section title="All pages">
        <ul className="space-y-1 pl-1">
          <li><code>/</code> and <code>/guide</code> · this guide</li>
          <li><code>/app</code> · student app home. Also <code>/drop</code>, <code>/bolt</code>, <code>/99</code>, <code>/eatright</code>, <code>/reorder</code>, <code>/r/&lt;restaurant&gt;</code>, <code>/cart</code>, <code>/pay</code>, <code>/track/&lt;order&gt;</code>, <code>/savings</code>, <code>/friends/&lt;code&gt;</code>, <code>/join/&lt;code&gt;</code></li>
          <li><code>/demo</code> · demo panel</li>
          <li><code>/ops</code> · ops view</li>
        </ul>
        <p>{hosted ? 'Signing in is optional: open the demo panel, find Data source, press Sign in to Swiggy, then switch to Live. Everything also works without it.' : 'Sign-in to Swiggy is only needed for live mode; everything else works without it.'}</p>
      </Section>

      <Section title="Try it in two minutes">
        <ol className="list-decimal space-y-1 pl-5">
          <li>Open the <Link className="font-bold text-brand underline" to="/demo">Demo panel</Link> and press <b>Reset demo</b>, then <b>Jump to 10:28 pm Thu</b>. A drop opens.</li>
          <li>In the <Link className="font-bold text-brand underline" to="/app" target="_blank">Student app</Link>, tap the orange <b>H12 drop open</b> banner and pick a restaurant.</li>
          <li>Add a dish, open the cart and note <b>You save ₹25 with this drop</b>. Then pay (nothing is charged) and tap <b>Track order</b>.</li>
          <li>Back on Home, tap <b>Order with friends</b>. Copy the invite link into another browser or phone, enter any phone number and the OTP <b>1234</b>, and order. Or press <b>Friends join</b> in the demo panel.</li>
          <li>Watch the <Link className="font-bold text-brand underline" to="/ops">Ops view</Link>: the drop fills up, the economics test shows whether the drop pays for itself, and riders are assigned when the drop closes.</li>
        </ol>
      </Section>

      <Section title="Student app screens">
        <ul className="list-disc space-y-1 pl-5">
          <li><b>Food</b> · home with search, cuisines and restaurants, plus the drop banner when a drop is open.</li>
          <li><b>Drop</b> · the restaurants chosen for the current drop, with kitchen load and distance.</li>
          <li><b>Bolt</b> · the restaurants with the shortest delivery times.</li>
          <li><b>99 Store</b> · dishes at ₹99 or less from nearby menus.</li>
          <li><b>EatRight</b> · lighter dishes, picked by dish name.</li>
          <li><b>Reorder</b> · your past orders in this demo, with Track and Order again.</li>
        </ul>
        <p className="text-neutral-500">Bolt, 99 Store and EatRight are built by this prototype from the restaurant data. They are not Swiggy's own services.</p>
      </Section>

      <Section title="Real and simulated">
        <ul className="list-disc space-y-1 pl-5">
          <li><b>{hosted ? 'Sample data, or real after sign-in' : 'Real (live mode)'}</b> · {hosted ? 'by default restaurants and menus are invented and tagged “Sample data (not from Swiggy)”. After you sign in, restaurants, menus and photos are real and tagged “Live from Swiggy”; the cart stays simulated and your real Swiggy cart is never changed.' : 'restaurants, menus, photos and your cart come from Swiggy, tagged “Live from Swiggy”.'}</li>
          <li><b>Simulated</b> · the clock, payment, order status, riders, other students, forecasts and every fee and cost. They are marked “simulated” or “illustrative”.</li>
          <li>No order is ever placed with Swiggy and no money moves. After sign-in this site only reads your addresses, restaurants and menus, and your sign-in is kept in memory only.</li>
        </ul>
      </Section>

      <p className="text-center text-xs text-neutral-500">Student prototype for a case competition. Not affiliated with Swiggy.</p>
    </div>
  )
}
