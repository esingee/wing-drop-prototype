import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api, Source, useAppState, useSimNow } from '../api/client'
import { Countdown, Loading, useToast } from '../components/ui'
import { AssumptionInputs, DeskNav } from './OpsView'

export function DemoPanel() {
  const { data } = useAppState()
  const now = useSimNow()
  const qc = useQueryClient()
  const toast = useToast()
  const [params] = useSearchParams()
  const [count, setCount] = useState(7)
  const [notice, setNotice] = useState(() => !sessionStorage.getItem('cartNotice'))
  const live = data?.swiggy.mode === 'live'
  const addresses = useQuery({
    queryKey: ['addresses', data?.swiggy.mode], enabled: !!data && (!live || data.swiggy.signed_in), retry: false,
    queryFn: () => api<{ addresses: { id: string; label: string }[]; selected: string | null; source: Source }>('/addresses'),
  })
  if (!data) return <Loading />
  const hosted = !!data.swiggy.hosted
  const noSignin = hosted && !data.swiggy.signin  // public site with Swiggy sign-in switched off

  const run = (path: string, body: unknown = {}, done?: string) => async () => {
    try {
      await api(path, body)
      await qc.invalidateQueries()
      if (done) toast(done)
    } catch (e) { toast((e as Error).message) }
  }
  const resetCart = async () => {
    if (live && !data?.swiggy.hosted && !confirm('Empty your REAL Swiggy cart?')) return
    let problem = 'Items remain.'
    try {
      const { empty } = await api<{ empty: boolean }>('/demo/reset-swiggy-cart', {})
      qc.invalidateQueries()
      if (empty) return toast('Cart is empty')
    } catch (e) { problem = (e as Error).message }
    if (confirm(`${problem} Use flush_food_cart to clear the whole Swiggy cart?`)) await run('/demo/flush-swiggy-cart?confirmed=true', {}, 'Cart flushed')()
  }
  const block = (title: string, children: React.ReactNode) => <section className="card space-y-3"><h2 className="font-extrabold">{title}</h2>{children}</section>

  return (
    <div className="mx-auto max-w-5xl space-y-4 p-6">
      <header className="flex items-end justify-between pr-28"><h1 className="text-2xl font-black">Demo control panel</h1><DeskNav /></header>
      {params.get('signin') && <p className={`card text-sm font-bold ${params.get('signin') === 'ok' ? 'text-green-700' : 'text-red-700'}`}>{params.get('signin') === 'ok' ? 'Signed in to Swiggy.' : 'Swiggy sign-in failed. Fixture mode still works; check the backend log.'}</p>}
      <div className="grid gap-4 md:grid-cols-2">
        {block('Data source', <>
          {noSignin ? (
            <p className="text-sm">This public site uses sample data only. It never connects to Swiggy.</p>
          ) : (<>
          <div className="flex gap-2">
            {(['fixture', 'live'] as const).map((m) => (
              <button key={m} aria-pressed={data.swiggy.mode === m} className={data.swiggy.mode === m ? 'btn !py-2' : 'btn-ghost !py-2'} onClick={run('/mode', { mode: m })}>{m === 'live' ? 'Live' : 'Fixture'}</button>
            ))}
          </div>
          <p className="text-xs text-neutral-500">Switching clears the current drop and simulated orders. Fixture data: {data.swiggy.recorded ? 'recorded from Swiggy' : 'hand-written sample'}.</p>
          <p className="text-sm">Swiggy sign-in: <b>{data.swiggy.signed_in ? 'signed in' : 'not signed in'}</b></p>
          {data.swiggy.signed_in ? <button className="btn-sm" onClick={run('/auth/logout')}>Forget sign-in</button>
            : <a className="btn-sm inline-block" href="/api/auth/login">Sign in to Swiggy</a>}
          {hosted && !data.swiggy.signed_in && <p className="text-xs text-neutral-500">Optional. Signing in lets this site read your saved addresses and nearby restaurants so you see live Swiggy data. Your sign-in is kept in memory only and is forgotten when you press Forget sign-in or leave. Without it, everything works with sample data.</p>}
          {live && notice && (
            <p className="rounded-xl bg-amber-100 p-3 text-xs font-bold text-amber-900">{hosted ? 'Live mode reads real restaurants and menus. The cart here is simulated: your real Swiggy cart is never changed, and no order is placed.' : 'Live mode edits your real Swiggy cart. No order will be placed.'}
              <button className="btn-sm ml-2" onClick={() => { sessionStorage.setItem('cartNotice', '1'); setNotice(false) }}>Got it</button></p>
          )}
          </>)}
          {!noSignin && <label className="block text-xs font-semibold">Delivery address
            <select className="input mt-1" value={addresses.data?.selected ?? ''} disabled={!addresses.data}
              onChange={(e) => {
                const a = addresses.data!.addresses.find((x) => x.id === e.target.value)!
                if (!live || confirm(`Use “${a.label}” for this demo?`)) run('/addresses/select', { address_id: a.id }, 'Address selected')()
              }}>
              <option value="" disabled>Choose an address</option>
              {addresses.data?.addresses.map((a) => <option key={a.id} value={a.id}>{a.label}</option>)}
            </select>
          </label>}
        </>)}
        {block('Simulated clock', <>
          <p className="text-3xl font-black tabular-nums">{new Date(now).toLocaleString('en-IN', { weekday: 'short', hour: 'numeric', minute: '2-digit', second: '2-digit' })}</p>
          <div className="flex gap-2">{[1, 10, 60].map((s) => <button key={s} aria-pressed={data.speed === s} className={data.speed === s ? 'btn !py-2' : 'btn-ghost !py-2'} onClick={run('/demo/clock', { speed: s })}>{s}×</button>)}</div>
          <button className="btn-ghost w-full" onClick={run('/demo/clock', { demo_start: true })}>Jump to 10:28 pm Thu</button>
          <p className="text-xs text-neutral-500">A drop opens by itself in these busy hours. Jump to one:</p>
          <div className="flex flex-wrap gap-2">
            {data.forecast.filter((p) => p.busy).map(({ hour }) => (
              <button key={hour} className="btn-sm" onClick={run('/demo/clock', { jump_to: `${data.now.slice(0, 10)}T${String(hour).padStart(2, '0')}:00:00` })}>
                {hour % 12 || 12} {hour < 12 ? 'am' : 'pm'}
              </button>
            ))}
          </div>
          <p className="text-xs text-neutral-500">Each drop stays open for {data.assumptions.window_min} simulated minutes. At any other time, use “Open drop now”.</p>
        </>)}
        {block('Drop', <>
          <p className="text-sm">{data.drop ? <>{data.drop.id}: <b>{data.drop.status}</b> · {data.drop.joined} orders {data.drop.status === 'open' && <Countdown to={data.drop.closes_at} />}</> : 'No drop yet'}</p>
          <div className="flex flex-wrap gap-2">
            <button className="btn !py-2" onClick={run('/drops/open')}>Open drop now</button>
            <button className="btn-ghost !py-2" onClick={run('/drops/close')}>Close drop now</button>
            <button className="btn-ghost !py-2" onClick={run('/demo/simulate-order', { count: 1 })}>Add simulated order</button>
            <button className="btn-ghost !py-2" onClick={run('/demo/live-surge', {}, 'Order surge: the live threshold will open a drop')}>Simulate order surge</button>
          </div>
          <div className="flex items-center gap-2">
            <input type="number" min={2} max={30} aria-label="Orders to auto-fill" className="input !w-20" value={count} onChange={(e) => setCount(Number(e.target.value))} />
            <button className="btn-ghost !py-2" onClick={run('/demo/simulate-order', { count })}>Auto-fill {count} orders</button>
          </div>
          <button className="btn-ghost !py-2" onClick={run('/demo/friends-join', { count: 3, group_code: data.group_code }, 'Friends are joining')}>Friends join</button>
        </>)}
        {block('Economics assumptions (illustrative)',
          <AssumptionInputs keys={[['c_solo_trip', 'C solo trip'], ['b_batch_trip', 'B batch trip'], ['small_order_fee', 'Small-order fee'], ['small_order_threshold', 'Threshold'], ['reduced_delivery_fee', 'Reduced delivery']]} />)}
        {block('Reset', <>
          <button className="btn-ghost w-full" onClick={() => { sessionStorage.removeItem('hostGroup'); run('/demo/reset', {}, 'Demo reset')() }}>{hosted ? 'Reset demo' : 'Reset demo (keeps your Swiggy cart)'}</button>
          {!noSignin && <button className="btn-ghost w-full !text-red-700" onClick={resetCart}>{hosted ? 'Clear simulated cart' : 'Reset my Swiggy cart'}</button>}
        </>)}
      </div>
    </div>
  )
}
