import { useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Line, LineChart, ReferenceArea, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, AppState, useAppState } from '../api/client'
import { clockTime, Countdown, inr, Loading, SimTag, SourceTag, useToast } from '../components/ui'

type LogEntry = { id: number; ts: string; mode: 'live' | 'fixture' | 'fallback'; tool: string; args: string; ok: boolean; latency_ms: number; error?: string }

export function DeskNav() {
  return (
    <nav className="flex gap-4 text-sm font-bold">
      <Link className="text-brand" to="/ops">Ops view</Link><Link className="text-brand" to="/demo">Demo panel</Link><Link className="text-brand" to="/guide">Guide</Link>
      <a className="text-brand" href="/app" target="_blank" rel="noreferrer">Student app ↗</a>
    </nav>
  )
}

function Panel({ title, tag, children, className = '' }: { title: string; tag?: React.ReactNode; children: React.ReactNode; className?: string }) {
  return <section className={`card ${className}`}><div className="mb-2 flex items-center justify-between gap-2"><h2 className="font-extrabold">{title}</h2>{tag}</div>{children}</section>
}

function Forecast({ state }: { state: AppState }) {
  const hour = new Date(state.now).getHours()
  return (
    <Panel title={`Forecast · ${state.hostel.name}, today`} tag={<SimTag>Forecast from synthetic history (illustrative)</SimTag>}>
      <div className="h-52">
        <ResponsiveContainer>
          <LineChart data={state.forecast} margin={{ top: 16, right: 8 }}>
            <XAxis dataKey="hour" type="number" domain={[0, 23]} ticks={[0, 4, 8, 12, 16, 20]} fontSize={11} />
            <YAxis fontSize={11} width={28} />
            <Tooltip formatter={(v) => [v, 'expected orders']} labelFormatter={(h) => `${h}:00`} />
            {state.forecast.filter((p) => p.busy).map((p) => <ReferenceArea key={p.hour} x1={Math.max(0, p.hour - 0.5)} x2={Math.min(23, p.hour + 0.5)} fill="#fc8019" fillOpacity={0.2} stroke="none" />)}
            <ReferenceLine x={hour} stroke="#111" strokeDasharray="4 2" label={{ value: 'now', fontSize: 11, position: 'top' }} />
            <Line dataKey="expected" stroke="#fc8019" strokeWidth={2} dot={false} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <p className="text-xs text-neutral-500">Shaded = busy slot: a drop opens when the hostel enters one.</p>
    </Panel>
  )
}

function LiveDrop({ state }: { state: AppState }) {
  const d = state.drop
  if (!d) return <Panel title="Live drop"><p className="text-sm text-neutral-500">No drop yet. Jump to a busy slot or press “Open drop now” in the demo panel.</p></Panel>
  return (
    <Panel title={`Drop ${d.id} · ${d.status}`} tag={d.status === 'open' ? <Countdown to={d.closes_at} className="text-xl font-black text-brand" /> : <SimTag>Simulated</SimTag>}>
      <p className="text-xs text-neutral-500">Trigger: {d.trigger} · opened {clockTime(d.opens_at)} · forecast {d.forecast_orders} orders this hour</p>
      <table className="mt-2 w-full text-left text-xs">
        <thead className="text-neutral-500"><tr><th>Restaurant <SourceTag source={d.source} /></th><th>Kitchen load*</th><th>Prep*</th><th>Distance</th></tr></thead>
        <tbody>{d.restaurants.map((r) => <tr key={r.id} className="border-t"><td className="py-1 font-semibold">{r.name}</td><td>{r.kitchen_load_pct}%</td><td>{r.prep_time_min} min</td><td>{r.distance_km} km</td></tr>)}</tbody>
      </table>
      <p className="mt-1 text-[10px] text-neutral-500">*Simulated. Route positions are simulated too (Swiggy MCP returns no coordinates).</p>
      <p className="mt-3 text-sm font-bold">{d.joined} orders joined · {inr(d.fees_waived)} fees waived</p>
      {d.absorbed > 0 && <p className="text-sm font-bold text-orange-700">Promise honoured: cost absorbed {inr(d.absorbed)}</p>}
      <div className="max-h-44 overflow-y-auto">
        {d.orders.map((o) => (
          <div key={o.id} data-testid="ops-order" className="flex justify-between gap-2 border-t py-1 text-xs">
            <span>{o.id} · {o.persona}{o.demo_friend && ' (demo)'}</span><span className="truncate">{o.restaurant_name}</span><b>{inr(o.total)}</b>
          </div>
        ))}
      </div>
    </Panel>
  )
}

export function AssumptionInputs({ keys }: { keys: [string, string][] }) {
  const { data } = useAppState()
  const [draft, setDraft] = useState<Record<string, string>>({})
  const toast = useToast()
  const save = async (key: string) => {
    const raw = draft[key]
    setDraft(({ [key]: _, ...rest }) => rest)
    if (raw === undefined || raw === '') return
    try { await api('/demo/assumptions', { [key]: Number(raw) }) } catch { toast('Enter a sensible positive number') }
  }
  return (
    <div className="flex flex-wrap gap-3">
      {keys.map(([key, label]) => (
        <label key={key} className="text-xs font-semibold text-neutral-600">{label}
          <input type="number" min={0} className="input mt-1 !w-28" value={draft[key] ?? data?.assumptions[key] ?? ''}
            onChange={(e) => setDraft({ ...draft, [key]: e.target.value })} onBlur={() => save(key)} onKeyDown={(e) => e.key === 'Enter' && save(key)} />
        </label>
      ))}
    </div>
  )
}

function Economics({ state }: { state: AppState }) {
  const e = state.drop?.economics ?? state.economics_idle
  return (
    <Panel title="Economics test" tag={<SimTag>All values illustrative</SimTag>}>
      <p className="text-center font-mono text-xl font-bold">C − B/N ≥ F</p>
      <p className="my-2 text-center font-mono text-sm">{inr(e.c)} − {inr(e.b)}/{e.n || 'N'} {e.saving_per_order === null ? '' : `= ${inr(e.saving_per_order)}`} ≥ {inr(e.f)}</p>
      <p data-testid="econ-badge" className={`rounded-xl py-2 text-center text-sm font-black ${e.orders === 0 ? 'bg-neutral-100 text-neutral-500' : e.passes ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'}`}>
        {e.orders === 0 ? 'Waiting for orders' : e.passes ? 'PASS: the waiver pays for itself' : 'FAIL: waiver not covered yet'}
      </p>
      <p className="mt-2 text-xs text-neutral-600">{e.orders} orders on {e.trips} rider trip(s), so N = {e.n} per trip. Break-even N = {e.break_even_n ?? 'none (F ≥ C)'}.</p>
      <p className="mb-2 text-xs text-neutral-500">C = solo delivery cost, B = one batched trip, F = average fee waived per order.</p>
      <AssumptionInputs keys={[['c_solo_trip', 'C (₹)'], ['b_batch_trip', 'B (₹)']]} />
    </Panel>
  )
}

function Batches({ state }: { state: AppState }) {
  const batches = state.batches
  return (
    <Panel title={batches.length ? `Rider batches · drop ${batches[0].id.split('-')[0]}` : 'Rider batches'} tag={<SimTag>Simulated dispatch</SimTag>} className="lg:col-span-3">
      {!batches.length ? <p className="text-sm text-neutral-500">Orders are batched when the window closes.</p> : (
        <div className="grid gap-3 md:grid-cols-3">
          {batches.map((b) => (
            <div key={b.id} data-testid="batch" className="rounded-xl border p-3 text-sm">
              <p className="font-bold">🛵 {b.rider} · {b.order_ids.length} orders{b.friends ? ` · ${b.friends} from the friends group` : ''}</p>
              <p className="text-xs">{b.route_names.join(' → ')} → {state.hostel.entrance_label}</p>
              <p className="mt-1 text-xs">ETA {b.eta_min} min · at most +{b.eta_delta_min} min vs a solo order</p>
              <p className="text-xs text-neutral-500">Earliest orderer waits up to {b.max_extra_wait_min} min extra for the batch.</p>
            </div>
          ))}
        </div>
      )}
    </Panel>
  )
}

export function McpLog() {
  const log = useQuery({ queryKey: ['log'], queryFn: () => api<LogEntry[]>('/ops/mcp-log'), refetchInterval: 2000 })
  const rows = [...(log.data ?? [])].reverse()
  const colour = { live: 'bg-green-100 text-green-800', fixture: 'bg-neutral-100 text-neutral-600', fallback: 'bg-amber-100 text-amber-800' }
  return (
    <Panel title="MCP call log" tag={<span className="text-xs text-neutral-500">{rows.length} calls · live = real Swiggy MCP</span>} className="lg:col-span-3">
      <div className="max-h-80 overflow-auto">
        <table className="w-full text-left text-xs">
          <thead className="sticky top-0 bg-white text-neutral-500"><tr><th>Time</th><th>Mode</th><th>Tool</th><th>Arguments (redacted)</th><th>Latency</th><th>Result</th></tr></thead>
          <tbody className="font-mono">
            {rows.map((r) => (
              <tr key={r.id} data-testid="log-row" className="border-t align-top">
                <td className="py-1 pr-2">{r.ts}</td>
                <td className="pr-2"><span className={`rounded px-1.5 ${colour[r.mode]}`}>{r.mode}</span></td>
                <td className="pr-2 font-bold">{r.tool}</td>
                <td className="max-w-md break-all pr-2">{r.args}</td>
                <td className="pr-2">{r.latency_ms} ms</td>
                <td className={r.ok ? 'text-green-700' : 'text-red-700'}>{r.ok ? 'OK' : r.error}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  )
}

const LEGEND = [
  ['Restaurants', 'search_restaurants', 'Which 2–3 are in the drop, kitchen load'],
  ['Menus, variants, add-ons', 'get_restaurant_menu, search_menu', 'Nothing'],
  ['Cart', 'update_food_cart, get_food_cart', 'Fee-waiver lines on top'],
  ['Payment options', 'get_payment_options', 'The payment itself'],
  ['Order and tracking', 'Never called', 'Order ID, rider, ETA'],
  ['Drop, forecast, batching', 'Not in MCP', 'All of it'],
  ['Friends', 'Only your cart is real', 'Personas and OTP sign-in'],
]

export function OpsView() {
  const { data, dataUpdatedAt } = useAppState()
  const [, force] = useState(0)
  useEffect(() => force((n) => n + 1), [dataUpdatedAt])
  if (!data) return <Loading />
  const fixture = data.swiggy.mode === 'fixture'
  return (
    <div className="mx-auto max-w-7xl space-y-4 p-6">
      <header className="flex flex-wrap items-end justify-between gap-3 pr-28">
        <div><h1 className="text-2xl font-black">Wing Drop operations</h1><p className="text-sm text-neutral-600">What Swiggy would build · simulated time {clockTime(data.now)} · {fixture ? 'fixture mode' : 'live mode'}</p></div>
        <DeskNav />
      </header>
      <div className="grid gap-4 lg:grid-cols-3">
        <Forecast state={data} />
        <LiveDrop state={data} />
        <Economics state={data} />
        <Batches state={data} />
        <McpLog />
        <Panel title="Real vs simulated" className="lg:col-span-3">
          <table className="w-full text-left text-xs">
            <thead className="text-neutral-500"><tr><th>Part</th><th>Real (Swiggy MCP){fixture && ': replayed from saved data in fixture mode'}</th><th>Simulated</th></tr></thead>
            <tbody>{LEGEND.map((row) => <tr key={row[0]} className="border-t">{row.map((c, i) => <td key={i} className="py-1">{c}</td>)}</tr>)}</tbody>
          </table>
        </Panel>
      </div>
    </div>
  )
}
