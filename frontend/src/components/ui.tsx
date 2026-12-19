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
  return <div className="pointer-events-none fixed right-2 top-2 z-50 rounded-full bg-neutral-900/85 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-white">Prototype</div>
}

export function SourceTag({ source }: { source?: Source }) {
  const { data } = useAppState()
  if (!source) return null
  const saved = data?.swiggy.recorded ? 'Recorded Swiggy data' : 'Sample data (not from Swiggy)'
  const text = source === 'live' ? 'Live from Swiggy' : source === 'fallback' ? `Swiggy MCP unavailable · ${saved.toLowerCase()}` : saved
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

export function DropBanner({ compact = false }: { compact?: boolean }) {
  const { data } = useAppState()
  const drop = data?.drop
  if (!drop || drop.status !== 'open') return null
  return (
    <Link to="/drop" data-testid="drop-banner" className="block rounded-2xl bg-brand p-4 text-white shadow-md">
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
export function Phone({ title, children, footer, back = true }: { title: ReactNode; children: ReactNode; footer?: ReactNode; back?: boolean }) {
  const navigate = useNavigate()
  return (
    <div className="flex min-h-screen items-start justify-center sm:items-center sm:py-4">
      <div className="flex h-screen w-full transform-gpu flex-col overflow-hidden bg-white sm:h-[844px] sm:max-h-[96vh] sm:w-[390px] sm:rounded-[2.2rem] sm:border-8 sm:border-neutral-900 sm:shadow-2xl">
        <header className="flex items-center gap-3 border-b border-neutral-100 px-4 py-3">
          {back && <button aria-label="Back" className="text-xl" onClick={() => navigate(-1)}>←</button>}
          <div className="min-w-0 flex-1">{title}</div>
        </header>
        <main className="flex-1 space-y-3 overflow-y-auto p-4">{children}</main>
        {footer && <footer className="border-t border-neutral-100 p-3">{footer}</footer>}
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
        <Link className="btn-sm" to="/">Home</Link>
      </div>
    </div>
  )
}
