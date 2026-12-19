import { useQuery } from '@tanstack/react-query'
import { QRCodeSVG } from 'qrcode.react'
import { useEffect } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, Group } from '../api/client'
import { Countdown, ErrorNote, inr, Loading, Phone, SimTag, useToast } from '../components/ui'

export const useGroup = (code: string) =>
  useQuery({ queryKey: ['group', code], queryFn: () => api<Group>(`/groups/${code}`), refetchInterval: 2000, retry: false })

export function Board({ group }: { group: Group }) {
  return (
    <div className="card">
      <div className="flex justify-between text-sm font-extrabold">
        <span>Group board</span>
        {group.open && group.closes_at ? <Countdown to={group.closes_at} /> : <span className="text-neutral-500">Window closed</span>}
      </div>
      {group.members.map((m) => (
        <div key={m.persona_id} data-testid="member" className="flex items-center gap-3 border-b border-neutral-100 py-2 last:border-0">
          <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-orange-100 text-sm font-black text-brand">{m.name[0]}</span>
          <div className="min-w-0">
            <p className="text-sm font-bold">{m.name} {m.demo_friend && <span className="rounded bg-neutral-100 px-1 text-[10px] font-semibold text-neutral-500">demo friend</span>}</p>
            <p className="text-xs text-neutral-500">{m.status === 'ordered' ? `Ordered from ${m.restaurant} · ${inr(m.amount)}` : 'Deciding…'}</p>
          </div>
        </div>
      ))}
      <p className="mt-2 text-[11px] text-neutral-500">Everyone orders and pays for their own food. No shared cart, no splitting.</p>
    </div>
  )
}

export function Friends() {
  const { code = '' } = useParams()
  const group = useGroup(code)
  const toast = useToast()
  const link = `${location.origin}/join/${code}`
  useEffect(() => sessionStorage.setItem('hostGroup', code), [code])
  if (group.error) return <Phone title={<b>Friends</b>}><ErrorNote error={group.error} /></Phone>
  if (!group.data) return <Phone title={<b>Friends</b>}><Loading /></Phone>
  return (
    <Phone title={<b>Order with friends</b>} footer={group.data.open && <Link className="btn block" to="/drop">Order your food</Link>}>
      <div className="card flex items-center gap-4">
        <QRCodeSVG value={link} size={92} />
        <div className="min-w-0 text-xs">
          <p className="font-bold">Invite your wing</p>
          <a className="block break-all text-brand underline" data-testid="invite-link" href={link} target="_blank" rel="noreferrer">{link}</a>
          <button className="btn-sm mt-2" onClick={() => navigator.clipboard.writeText(link).then(() => toast('Link copied'), () => toast('Copy the link above'))}>Copy link</button>
        </div>
      </div>
      <SimTag>No app needed · simulated sign-in</SimTag>
      <Board group={group.data} />
    </Phone>
  )
}
