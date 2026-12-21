import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { api, OrderView, useAppState } from '../api/client'
import { clockTime, Countdown, ErrorNote, inr, Loading, Phone, SimTag } from '../components/ui'

const STEPS = ['Placed', 'Preparing', 'Picked up', 'Arriving', 'Delivered at H12 entrance']

export function Tracking() {
  const { id } = useParams()
  const { data: state } = useAppState()
  const order = useQuery({ queryKey: ['order', id], queryFn: () => api<OrderView>(`/orders/${id}`), refetchInterval: 1000, retry: false })
  const o = order.data
  const title = <><p className="text-sm font-extrabold">Order {id}</p><SimTag>Simulated tracking</SimTag></>
  if (order.error) return <Phone title={title}><ErrorNote error={order.error} /></Phone>
  if (!o) return <Phone title={title}><Loading /></Phone>
  return (
    <Phone grey title={title} back={false} footer={<Link className="btn-ghost block" to="/app">Home</Link>}>
      {o.waiting_for_window && o.closes_at ? (
        <div className="rounded-2xl bg-add p-5 text-white shadow-lg">
          <p className="font-extrabold">Your drop is being prepared</p>
          <p className="text-sm">Window closes in <Countdown to={o.closes_at} className="font-black" /></p>
        </div>
      ) : (
        <div className="card">
          <p className="text-xs font-bold text-neutral-500">{o.step === 4 ? 'Delivered' : 'Estimated arrival'}</p>
          <p className="text-2xl font-black">{o.arrive_at && clockTime(o.arrive_at)}</p>
          {o.drop_id && <p className="text-sm">{o.step === 4 ? 'Arrived' : 'Arriving'} with {o.others} other {state?.hostel.id} order{o.others === 1 ? '' : 's'}</p>}
        </div>
      )}
      {o.rider && (
        <div className="card text-sm">
          <p className="font-bold">🛵 {o.rider.name} · carrying {o.rider.carrying} order{o.rider.carrying === 1 ? '' : 's'}</p>
          <p className="text-xs text-neutral-500">Batch ETA {o.rider.eta_min} min (illustrative)</p>
          <ol className="mt-2 list-decimal pl-5">{o.rider.route.map((stop) => <li key={stop}>{stop}</li>)}</ol>
        </div>
      )}
      <ol className="card">
        {STEPS.map((label, i) => (
          <li key={label} className={`flex items-center gap-3 py-1.5 text-sm ${i <= o.step ? 'font-bold' : 'text-neutral-400'}`} aria-current={i === o.step ? 'step' : undefined}>
            <span className={`h-3 w-3 rounded-full ${i <= o.step ? 'bg-brand' : 'bg-neutral-200'}`} />{label}
          </li>
        ))}
      </ol>
      <div className="card text-sm">
        <p className="font-bold">{o.restaurant_name}</p>
        {o.items.map((i) => <p key={i.name}>{i.quantity} × {i.name}</p>)}
        <p className="mt-1 text-neutral-500">Paid {inr(o.total)} (simulated)</p>
      </div>
      {o.step === 4 && o.drop_id && <Link className="btn block" to="/savings">See your savings</Link>}
    </Phone>
  )
}

export function Savings() {
  const { data } = useAppState()
  return (
    <Phone title={<b>Drop savings</b>} footer={<Link className="btn block" to="/app">Done</Link>}>
      {!data ? <Loading /> : (
        <div className="rounded-3xl bg-gradient-to-br from-brand to-orange-700 p-6 text-center text-white">
          <p className="text-sm font-bold">This month you saved</p>
          <p className="my-2 text-5xl font-black">{inr(data.savings.saved)}</p>
          <p className="text-sm">on fees through {data.savings.drops} drop{data.savings.drops === 1 ? '' : 's'}</p>
          <p className="mt-3 text-[11px] opacity-80">Simulated. Fees are illustrative.</p>
        </div>
      )}
    </Phone>
  )
}
