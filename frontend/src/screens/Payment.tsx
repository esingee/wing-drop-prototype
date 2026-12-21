import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, ApiError, Order, Source } from '../api/client'
import { ErrorNote, inr, Loading, Phone, SimTag, SourceTag, useToast } from '../components/ui'
import { useCart } from './MenuScreen'

export const wait = (ms: number) => new Promise((r) => setTimeout(r, ms))
const PLACEHOLDERS = ['UPI', 'Card', 'Swiggy Money'].map((n) => ({ id: n, name: `${n} (placeholder)` }))

export function Payment() {
  const cart = useCart()
  const options = useQuery({ queryKey: ['payment-options'], retry: false, queryFn: () => api<{ items: { id: string; name: string }[]; source: Source }>('/payment-options') })
  const [method, setMethod] = useState<string>()
  const [phase, setPhase] = useState<'idle' | 'paying' | Order>('idle')
  const qc = useQueryClient()
  const navigate = useNavigate()
  const toast = useToast()
  const methods = options.data?.items.length ? options.data.items : PLACEHOLDERS
  const selected = method ?? methods[0].id

  if (typeof phase === 'object')
    return (
      <Phone title={<b>Payment</b>} back={false}>
        <div className="card text-center">
          <p className="text-4xl">✅</p>
          <p className="mt-2 font-extrabold">Payment successful (simulated, no money moved)</p>
          <p className="mt-1 text-sm text-neutral-500">Order {phase.id}</p>
          <SimTag>Order simulated</SimTag>
        </div>
        <Link className="btn block" to={`/track/${phase.id}`}>Track order</Link>
      </Phone>
    )
  if (phase === 'paying') return <Phone title={<b>Payment</b>} back={false}><div className="mx-auto mt-24 h-10 w-10 animate-spin rounded-full border-4 border-brand border-t-transparent" /><Loading label="Processing simulated payment…" /></Phone>
  if (cart.error) return <Phone title={<b>Payment</b>}><ErrorNote error={cart.error} retry={() => cart.refetch()} /></Phone>
  if (!cart.data) return <Phone title={<b>Payment</b>}><Loading /></Phone>
  if (!cart.data.cart.items.length) return <Phone title={<b>Payment</b>}><p className="card text-sm">Nothing to pay for.</p><Link className="btn block" to="/app">Home</Link></Phone>

  async function pay() {
    const inDrop = cart.data!.quote.in_drop
    setPhase('paying')
    try {
      const [order] = await Promise.all([
        api<Order>('/orders', { expect_drop: inDrop, group_code: sessionStorage.getItem('hostGroup') }), wait(1500)])
      qc.invalidateQueries()
      setPhase(order)
    } catch (e) {
      setPhase('idle')
      toast((e as Error).message)
      if (e instanceof ApiError && e.detail.need === 'review') { await cart.refetch(); navigate('/cart') }
    }
  }

  return (
    <Phone grey title={<b>Payment Options</b>} footer={<button className="btn-green w-full" onClick={pay}>Pay {inr(cart.data.pay_total)}</button>}>
      <p className="rounded-xl bg-orange-50 px-3 py-2 text-sm font-bold text-orange-800">Payment simulated, no money moves</p>
      {options.data?.items.length ? <SourceTag source={options.data.source} /> : null}
      {methods.map((m) => (
        <label key={m.id} className="card flex items-center gap-3 text-sm font-semibold">
          <input type="radio" className="accent-(--color-brand)" checked={selected === m.id} onChange={() => setMethod(m.id)} />{m.name}
        </label>
      ))}
    </Phone>
  )
}
