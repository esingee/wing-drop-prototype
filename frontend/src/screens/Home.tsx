import { useMutation, useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { api, Group, Restaurant, Source, useAppState } from '../api/client'
import { DropBanner, ErrorNote, Loading, Phone, SourceTag, useToast } from '../components/ui'

export function RestaurantRow({ r, to, extra }: { r: { id: string; name: string; cuisines: string[]; rating?: number; eta?: number }; to: string; extra?: React.ReactNode }) {
  return (
    <Link to={to} className="card flex gap-3">
      <div className="grid h-14 w-14 shrink-0 place-items-center rounded-xl bg-orange-50 text-xl font-black text-brand">{r.name[0]}</div>
      <div className="min-w-0">
        <p className="truncate font-bold">{r.name}</p>
        <p className="text-xs text-neutral-500">{r.rating ? `★ ${r.rating} · ` : ''}{r.eta ? `${r.eta} min · ` : ''}{r.cuisines.slice(0, 2).join(', ')}</p>
        {extra}
      </div>
    </Link>
  )
}

export function Home() {
  const { data } = useAppState()
  const navigate = useNavigate()
  const toast = useToast()
  const list = useQuery({ queryKey: ['restaurants', data?.swiggy.mode], enabled: !!data, retry: false,
    queryFn: () => api<{ items: Restaurant[]; source: Source }>('/restaurants') })
  const friends = useMutation({ mutationFn: () => api<Group>('/groups', {}), onSuccess: (g) => navigate(`/friends/${g.code}`), onError: (e) => toast(e.message) })
  const open = data?.drop?.status === 'open'

  return (
    <Phone back={false} title={<><p className="text-[11px] font-bold uppercase text-brand">Deliver to</p><p className="text-sm font-extrabold">{data?.hostel.entrance_label ?? '…'}</p></>}>
      <DropBanner />
      {!open && data && (
        <div className="card text-sm text-neutral-600">No drop open right now. We open one when {data.hostel.id} usually orders. You can still order solo.</div>
      )}
      <div className="grid grid-cols-2 gap-2">
        <button className="btn-ghost" onClick={() => document.getElementById('all')?.scrollIntoView({ behavior: 'smooth' })}>Order solo</button>
        <button className="btn" disabled={!open || friends.isPending} onClick={() => friends.mutate()}>Order with friends</button>
      </div>
      {data?.my_order_id && <Link className="block text-center text-sm font-bold text-brand" to={`/track/${data.my_order_id}`}>Track your last order →</Link>}
      {!!data?.savings.drops && <Link className="block text-center text-sm font-bold text-green-700" to="/savings">Your drop savings →</Link>}
      <h2 id="all" className="pt-2 font-extrabold">Restaurants near you</h2>
      <SourceTag source={list.data?.source} />
      {list.isLoading && <Loading />}
      {list.error && <ErrorNote error={list.error} retry={() => list.refetch()} />}
      {list.data?.items.length === 0 && <p className="text-sm text-neutral-500">No restaurants are open near you right now.</p>}
      {list.data?.items.map((r) => (
        <RestaurantRow key={r.id} to={`/r/${r.id}`} r={{ ...r, rating: r.avg_rating, eta: r.delivery_time_min }} />
      ))}
    </Phone>
  )
}
