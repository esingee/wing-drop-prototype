import { Link } from 'react-router-dom'
import { CartState } from '../api/client'
import { DropBanner, ErrorNote, inr, Loading, Phone, SimTag, SourceTag } from '../components/ui'
import { useCart, useChangeCart } from './MenuScreen'

const Row = ({ label, value, bold }: { label: React.ReactNode; value: React.ReactNode; bold?: boolean }) => (
  <div className={`flex justify-between gap-3 py-1 text-sm ${bold ? 'font-extrabold' : ''}`}><span>{label}</span><span className="text-right">{value}</span></div>
)

export function DropBill({ state }: { state: CartState }) {
  const { quote: q, cart } = state
  return (
    <div className="card border-orange-300">
      <SimTag />
      {q.in_drop ? (
        <>
          <Row label="Minimum order" value={q.min_order_waived ? `waived (${inr(q.min_order_waived)} short of ${inr(q.restaurant_min)})` : 'waived'} />
          <Row label="Small-order fee" value={q.small_order_fee_waived ? `₹0 (was ${inr(q.small_order_fee_waived)})` : '₹0'} />
          <Row label="Delivery" value={q.delivery_fee ? `Reduced drop delivery ${inr(q.delivery_fee)}` : 'Free with Swiggy One (Student)'} />
        </>
      ) : (
        <>
          {!!q.min_order_shortfall && <Row label="Minimum order" value={`${inr(q.min_order_shortfall)} short of ${inr(q.restaurant_min)}`} />}
          <Row label="Small-order fee" value={inr(q.small_order_fee)} />
          <Row label="Delivery" value={q.delivery_fee ? inr(q.delivery_fee) : 'Free with Swiggy One (Student)'} />
        </>
      )}
      <Row label="Items + taxes" value={inr(cart.item_total + cart.taxes_and_charges)} />
      <hr className="my-1" />
      <Row bold label={q.in_drop ? 'Drop total (simulated)' : 'Solo total (simulated)'} value={inr(state.pay_total)} />
      <p className="text-[10px] text-neutral-500">Fees, minimums and thresholds are illustrative.</p>
    </div>
  )
}

export function Cart() {
  const cart = useCart()
  const change = useChangeCart()
  if (cart.isLoading) return <Phone title={<b>Cart</b>}><Loading label="Reading your Swiggy cart…" /></Phone>
  if (cart.error || !cart.data) return <Phone title={<b>Cart</b>}><ErrorNote error={cart.error} retry={() => cart.refetch()} /></Phone>
  const state = cart.data
  const c = state.cart
  if (!c.items.length)
    return <Phone title={<b>Cart</b>}><p className="card text-sm">Your cart is empty.</p><Link className="btn block" to="/app">Browse restaurants</Link></Phone>
  // A drop-short solo order would be blocked by the restaurant minimum.
  const blocked = !state.quote.in_drop && state.quote.min_order_shortfall > 0
  return (
    <Phone grey title={<><p className="text-sm font-extrabold">{c.restaurant_name}</p><SourceTag source={state.source} /></>}
      footer={blocked
        ? <button className="btn-green w-full" disabled>Add {inr(state.quote.min_order_shortfall)} more to meet the minimum</button>
        : <Link className="btn-green block" to="/pay">Proceed to pay {inr(state.pay_total)}</Link>}>
      <DropBanner compact />
      {state.quote.savings > 0 && <p className="rounded-xl bg-green-100 px-3 py-2 text-sm font-bold text-green-800">You save {inr(state.quote.savings)} with this drop</p>}
      {state.over_cap && <p className="rounded-xl bg-red-100 px-3 py-2 text-sm font-bold text-red-800">Builders Club cart cap ({inr(state.cap)}); reduce items for the demo</p>}
      <div className="card">
        {c.items.map((i) => (
          <div key={i.name + JSON.stringify(i.line)} className="flex items-center gap-2 py-1.5 text-sm">
            <span className="flex-1 font-semibold">{i.name}</span>
            <div className="flex items-center rounded-lg border border-neutral-200 font-extrabold text-add shadow-sm">
              {([-1, 0, 1] as const).map((d) => d === 0 ? <span key={d} className="w-5 text-center">{i.line.quantity}</span> : (
                <button key={d} className="px-2.5 py-1 text-base" aria-label={`${d < 0 ? 'Remove' : 'Add'} one ${i.name}`} disabled={change.isPending}
                  onClick={() => change.mutate({ restaurant_id: c.restaurant_id!, restaurant_name: c.restaurant_name, line: i.line, delta: d })}>{d < 0 ? '−' : '+'}</button>
              ))}
            </div>
            <span className="w-14 text-right font-semibold">
              {i.original ? <s className="block text-xs font-normal text-neutral-400">{inr(i.original)}</s> : null}{inr(i.total)}
            </span>
          </div>
        ))}
      </div>
      <div className="card">
        <p className="pb-1 text-sm font-extrabold">Bill Details <span className="text-xs font-semibold text-neutral-500">· Swiggy cart</span></p>
        <Row label="Item total" value={inr(c.item_total)} />
        <Row label="Delivery charge" value={inr(c.delivery_charge)} />
        <Row label="Taxes and charges" value={inr(c.taxes_and_charges)} />
        <hr className="my-1 border-dashed" />
        <Row bold label="To Pay on Swiggy today" value={inr(c.to_pay)} />
      </div>
      <DropBill state={state} />
    </Phone>
  )
}
