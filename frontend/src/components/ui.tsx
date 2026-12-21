import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Source, useAppState, useSimNow } from '../api/client'

export const inr = (n: number) => `₹${Math.round(n * 100) / 100}`
export const clockTime = (iso: string | number) =>
  new Date(iso).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' })

const ToastContext = createContext<(m: string) => void>(() => {})
export const useToast = () => useContext(ToastContext)

export function ToastProvider({ children }: { children: ReactNode }) {
  const [message, setMessage] = useState('')
  const show = useCallback((m: string) => {
    setMessage(m)
    setTimeout(() => setMessage((cur) => (cur === m ? '' : cur)), 4000)
  }, [])
  useEffect(() => {
    const onFallback = () => show('Swiggy MCP unavailable, using recorded data')
    window.addEventListener('swiggy-fallback', onFallback)
    return () => window.removeEventListener('swiggy-fallback', onFallback)
  }, [show])
  return (
    <ToastContext.Provider value={show}>
      {children}
      {message && (
        <div role="alert" className="fixed inset-x-0 bottom-20 z-50 mx-auto w-fit max-w-[360px] rounded-xl bg-neutral-900 px-4 py-3 text-sm text-white shadow-lg">
          {message}
        </div>
      )}
    </ToastContext.Provider>
  )
}

export function PrototypeBadge() {
  const { data } = useAppState()
  return (
    <>
      <div className="pointer-events-none fixed right-2 top-2 z-50 rounded-full bg-neutral-900/85 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-white">Prototype</div>
      {data?.swiggy.hosted && <div className="pointer-events-none fixed bottom-1 left-1/2 z-[60] -translate-x-1/2 whitespace-nowrap rounded-full bg-neutral-900/80 px-3 py-0.5 text-[10px] font-semibold text-white">Student prototype · not affiliated with Swiggy</div>}
    </>
  )
}

export function SourceTag({ source }: { source?: Source }) {
  const { data } = useAppState()
  if (!source) return null
  const saved = data?.swiggy.recorded ? 'Recorded Swiggy data' : 'Sample data (not from Swiggy)'
  const text = source === 'live' ? 'Live from Swiggy' : source === 'simulated' ? 'Simulated cart · your Swiggy cart is untouched' : source === 'fallback' ? `Swiggy MCP unavailable · ${saved.toLowerCase()}` : saved
  return <span className={`inline-block rounded-md px-1.5 py-0.5 text-[10px] font-semibold ${source === 'live' ? 'bg-green-100 text-green-800' : 'bg-neutral-100 text-neutral-600'}`}>{text}</span>
}

export const SimTag = ({ children = 'Wing Drop (simulated)' }: { children?: ReactNode }) => (
  <span className="inline-block rounded-md bg-orange-100 px-1.5 py-0.5 text-[10px] font-semibold text-orange-800">{children}</span>
)

export function Countdown({ to, className = '' }: { to: string; className?: string }) {
  const now = useSimNow()
  const left = Math.max(0, Math.ceil((Date.parse(to) - now) / 1000))
  return <span className={`tabular-nums ${className}`}>{String(Math.floor(left / 60)).padStart(2, '0')}:{String(left % 60).padStart(2, '0')}</span>
}

const DISHES: [RegExp, string][] = [
  [/biryani/i, '🍛'], [/roll|wrap/i, '🌯'], [/momo/i, '🥟'], [/noodle/i, '🍜'], [/rice/i, '🍚'], [/pizza|slice/i, '🍕'],
  [/bread/i, '🥖'], [/cake|jamun|sweet/i, '🍰'], [/coffee|shake/i, '☕'], [/fries/i, '🍟'], [/dosa|idli|tiffin/i, '🥞'],
  [/chicken/i, '🍗'], [/dal|raita|makhani|dhaba/i, '🍲'],
  [/north indian/i, '🍲'], [/south indian/i, '🥞'], [/fast food/i, '🍔'], [/chinese/i, '🥡'], [/italian/i, '🍝'],
]

/** Swiggy's photo when the data has one; otherwise a drawn placeholder (sample data and offline). */
export function FoodImage({ src, name, className = '' }: { src?: string; name: string; className?: string }) {
  const [failed, setFailed] = useState(false)
  if (src?.startsWith('http') && !failed)
    return <img src={src} alt="" onError={() => setFailed(true)} className={`object-cover ${className}`} />
  return (
    <div aria-hidden className={`grid place-items-center bg-gradient-to-br from-amber-100 via-orange-100 to-rose-200 ${className}`}>
      <span className="text-4xl drop-shadow">{DISHES.find(([re]) => re.test(name))?.[1] ?? '🍽️'}</span>
    </div>
  )
}

export function Rating({ value, extra }: { value?: number; extra?: ReactNode }) {
  return (
    <span className="flex items-center gap-1 text-[13px] font-bold">
      {!!value && <><span className="grid h-4 w-4 place-items-center rounded-full bg-green-700 text-[9px] text-white">★</span>{value}</>}
      {!!value && !!extra && <span>•</span>}
      {extra}
    </span>
  )
}

export const VegMark = ({ veg }: { veg?: boolean }) => (
  <span aria-label={veg ? 'Veg' : 'Non-veg'} role="img" className={`grid h-4 w-4 shrink-0 place-items-center rounded border-2 ${veg ? 'border-green-700' : 'border-red-700'}`}>
    {veg ? <span className="h-1.5 w-1.5 rounded-full bg-green-700" /> : <span className="border-x-[4px] border-b-[7px] border-x-transparent border-b-red-700" />}
  </span>
)

export function DropBanner({ compact = false }: { compact?: boolean }) {
  const { data } = useAppState()
  const drop = data?.drop
  if (!drop || drop.status !== 'open') return null
  return (
    <Link to="/drop" data-testid="drop-banner" className="block rounded-2xl bg-gradient-to-br from-brand to-[#ef4f2b] p-4 text-white shadow-lg shadow-orange-200">
      <div className="flex items-baseline justify-between">
        <span className="text-lg font-extrabold">{data.hostel.id} drop open</span>
        <Countdown to={drop.closes_at} className="text-2xl font-black" />
      </div>
      {!compact && <p className="text-sm font-semibold">No minimum order · No small-order fee</p>}
      <p className="mt-1 text-xs opacity-90">{drop.joined} orders in · delivered together to the {data.hostel.entrance_label}</p>
    </Link>
  )
}

/** The student app: a 390x844 phone on a grey page. */
export function Phone({ title, children, footer, back = true, header, grey = false }: {
  title?: ReactNode; children: ReactNode; footer?: ReactNode; back?: boolean; header?: ReactNode; grey?: boolean }) {
  const navigate = useNavigate()
  return (
    <div className="flex min-h-screen items-start justify-center sm:items-center sm:py-4">
      <div className="flex h-screen w-full transform-gpu flex-col overflow-hidden bg-white sm:h-[844px] sm:max-h-[96vh] sm:w-[390px] sm:rounded-[2.2rem] sm:border-8 sm:border-neutral-900 sm:shadow-2xl">
        {!header && (
          <header className="z-10 flex items-center gap-3 bg-white px-4 py-3 shadow-sm">
            {back && <button aria-label="Back" className="text-xl" onClick={() => navigate(-1)}>←</button>}
            <div className="min-w-0 flex-1">{title}</div>
          </header>
        )}
        <main className={`flex-1 overflow-y-auto ${grey ? 'bg-neutral-100' : ''}`}>
          {header}
          <div className="space-y-3 p-4">{children}</div>
        </main>
        {footer && <footer className="bg-white p-3 shadow-[0_-4px_12px_rgba(0,0,0,0.06)]">{footer}</footer>}
      </div>
    </div>
  )
}

export const Loading = ({ label = 'Loading…' }) => <p className="py-8 text-center text-sm text-neutral-500">{label}</p>

export function ErrorNote({ error, retry }: { error: unknown; retry?: () => void }) {
  return (
    <div className="card text-sm">
      <p>{(error as Error)?.message ?? 'Something went wrong'}</p>
      <div className="mt-2 flex gap-2">
        {retry && <button className="btn-sm" onClick={retry}>Try again</button>}
        <Link className="btn-sm" to="/app">Home</Link>
      </div>
    </div>
  )
}
