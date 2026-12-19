import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { api, CartLine, useAppState } from '../api/client'
import { MenuView } from '../components/Menu'
import { ErrorNote, inr, Loading, SimTag, SourceTag, useToast } from '../components/ui'
import { Board, useGroup } from './Friends'
import { wait } from './Payment'

type Pick = { name: string; unit: number; line: CartLine }

/** Opens in an ordinary browser tab: no app, simulated OTP. */
export function Join() {
  const { code = '' } = useParams()
  const group = useGroup(code)
  const { data: state } = useAppState()
  const toast = useToast()
  const key = `friend-${code}`
  const [persona, setPersona] = useState(() => sessionStorage.getItem(key))
  const [phone, setPhone] = useState('')
  const [otp, setOtp] = useState('')
  const [sent, setSent] = useState(false)
  const [rid, setRid] = useState<string>()
  const [picks, setPicks] = useState<Pick[]>([])
  const [paying, setPaying] = useState(false)

  const page = (body: React.ReactNode) => (
    <div className="min-h-screen bg-white">
      <header className="border-b px-4 py-3"><p className="font-black text-brand">wing drop</p><p className="text-xs text-neutral-500">Join your friends · in your browser, no app needed</p></header>
      <div className="mx-auto max-w-lg space-y-3 p-4">{body}</div>
    </div>
  )
  if (group.error) return page(<ErrorNote error={group.error} />)
  if (!group.data || !state) return page(<Loading />)

  const me = group.data.members.find((m) => m.persona_id === persona)
  if (!me) {
    const join = async (e: React.FormEvent) => {
      e.preventDefault()
      if (!sent) return phone.replace(/\D/g, '').length >= 10 ? setSent(true) : toast('Enter a 10-digit phone number')
      try {
        const p = await api<{ id: string }>(`/groups/${code}/join`, { phone, otp })
        sessionStorage.setItem(key, p.id)
        setPersona(p.id)
        group.refetch()
      } catch (err) { toast((err as Error).message) }
    }
    return page(
      <form className="card space-y-3" onSubmit={join}>
        <SimTag>Simulated sign-in · no SMS is sent</SimTag>
        <input className="input" inputMode="tel" placeholder="Phone number" aria-label="Phone number" value={phone} onChange={(e) => setPhone(e.target.value)} />
        {sent && <input className="input" inputMode="numeric" placeholder="OTP (any 4–6 digits)" aria-label="OTP" value={otp} onChange={(e) => setOtp(e.target.value)} />}
        <button className="btn w-full">{sent ? 'Verify and join' : 'Get OTP'}</button>
      </form>,
    )
  }

  if (me.status === 'ordered' || !group.data.open)
    return page(<>
      <p className="card text-sm font-bold">{me.status === 'ordered' ? `You're in. Paid ${inr(me.amount)} (simulated, no money moved). Your food arrives with the drop at the ${state.hostel.entrance_label}.` : 'This drop window has closed.'}</p>
      <Board group={group.data} />
    </>)

  const drop = state.drop!
  const total = picks.reduce((t, p) => t + p.unit, 0)
  const order = async () => {
    setPaying(true)
    try {
      await Promise.all([api(`/groups/${code}/orders`, { persona_id: persona, restaurant_id: rid, items: picks.map((p) => p.line) }), wait(1500)])
      await group.refetch()
    } catch (e) { toast((e as Error).message) }
    setPaying(false)
  }

  if (!rid)
    return page(<>
      <Board group={group.data} />
      <h2 className="font-extrabold">Pick your restaurant</h2>
      <SourceTag source={drop.source} />
      {drop.restaurants.map((r) => (
        <button key={r.id} data-testid="join-restaurant" className="card block w-full text-left" onClick={() => setRid(r.id)}>
          <b>{r.name}</b><span className="block text-xs text-neutral-500">{r.cuisines.join(', ')} · {r.solo_eta_min} min</span>
        </button>
      ))}
    </>)

  return page(<>
    <button className="btn-sm" onClick={() => { setRid(undefined); setPicks([]) }}>← Restaurants</button>
    <MenuView rid={rid} onAdd={(item, line, unit) => setPicks((p) => [...p, { name: item.name, unit, line }])} />
    {!!picks.length && (
      <div className="card sticky bottom-2">
        {picks.map((p, i) => (
          <div key={i} className="flex justify-between text-sm"><span>{p.name}</span>
            <span>{inr(p.unit)} <button aria-label={`Remove ${p.name}`} className="ml-2 text-neutral-400" onClick={() => setPicks(picks.filter((_, j) => j !== i))}>✕</button></span></div>
        ))}
        <p className="my-1 text-[11px] text-neutral-500">No minimum · no small-order fee · delivery {inr(state.assumptions.reduced_delivery_fee)} · taxes added (illustrative)</p>
        <button className="btn w-full" disabled={paying} onClick={order}>{paying ? 'Processing simulated payment…' : `Pay for my food · ${inr(total)} + fees`}</button>
      </div>
    )}
  </>)
}
