import { useMutation, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, Group, Restaurant, Source, useAppState } from '../api/client'
import { BottomNav } from '../components/BottomNav'
import { DropBanner, ErrorNote, FoodImage, Loading, Phone, Rating, SourceTag, useToast } from '../components/ui'

function Card({ r }: { r: Restaurant }) {
  return (
    <Link to={`/r/${r.id}`} className="block min-w-0 transition active:scale-[.97]">
      <FoodImage src={r.image_url} name={`${r.name} ${r.cuisines.join(' ')}`} className="aspect-square w-full rounded-2xl shadow-md" />
      <p className="mt-2 truncate text-[15px] font-extrabold">{r.name}</p>
      <Rating value={r.avg_rating} extra={r.delivery_time_min && `${r.delivery_time_min} mins`} />
      <p className="truncate text-xs text-neutral-500">{r.cuisines.join(', ')}</p>
      {r.area && <p className="truncate text-xs text-neutral-500">{r.area}</p>}
    </Link>
  )
}

export function Home() {
  const { data } = useAppState()
  const navigate = useNavigate()
  const toast = useToast()
  const [search, setSearch] = useState('')
  const [cuisine, setCuisine] = useState('')
  const list = useQuery({ queryKey: ['restaurants', data?.swiggy.mode, data?.delivery.address_id], enabled: !!data, retry: false,
    queryFn: () => api<{ items: Restaurant[]; source: Source }>('/restaurants') })
  const friends = useMutation({ mutationFn: () => api<Group>('/groups', {}), onSuccess: (g) => navigate(`/friends/${g.code}`), onError: (e) => toast(e.message) })
  const open = data?.drop?.status === 'open'
  const all = list.data?.items ?? []
  const cuisines = [...new Set(all.flatMap((r) => r.cuisines))].slice(0, 10)
  const term = search.trim().toLowerCase()
  const shown = all.filter((r) => (!cuisine || r.cuisines.includes(cuisine)) && (!term || `${r.name} ${r.cuisines.join(' ')}`.toLowerCase().includes(term)))
  const toList = () => document.getElementById('all')?.scrollIntoView({ behavior: 'smooth' })

  return (
    <Phone back={false}
      header={
        <div className="rounded-b-3xl bg-brand px-4 pb-4 pt-4 text-white">
          <p className="flex items-center gap-1 text-lg font-extrabold">📍 <span className="truncate">{data?.delivery.label ?? '…'}</span></p>
          <label className="mt-3 flex items-center gap-2 rounded-2xl bg-white px-4 py-3 text-ink shadow-md">
            <input className="min-w-0 flex-1 text-sm outline-none" aria-label="Search restaurants" placeholder="Search for restaurants or cuisines"
              value={search} onChange={(e) => setSearch(e.target.value)} />
            <span aria-hidden className="text-neutral-400">🔍</span>
          </label>
        </div>
      }
      footer={<BottomNav />}>
      <DropBanner />
      {!open && data && (
        <div className="card text-sm text-neutral-600">No drop right now. You can still order solo.</div>
      )}
      <div className="grid grid-cols-2 gap-3">
        <button className="btn-ghost !rounded-2xl" onClick={toList}>Order solo</button>
        <button className="btn !rounded-2xl" disabled={!open || friends.isPending} onClick={() => friends.mutate()}>Order with friends</button>
      </div>
      {data?.my_order_id && <Link className="block text-center text-sm font-bold text-brand" to={`/track/${data.my_order_id}`}>Track your last order →</Link>}
      <Link className="block text-center text-xs font-bold text-neutral-400" to="/guide">How this prototype works</Link>
      {!!data?.savings.drops && <Link className="block text-center text-sm font-bold text-green-700" to="/savings">Your drop savings →</Link>}

      {!!cuisines.length && (
        <section>
          <h2 className="text-lg font-extrabold">What's on your mind?</h2>
          <div className="-mx-4 flex gap-3 overflow-x-auto px-4 py-2">
            {cuisines.map((c) => (
              <button key={c} aria-pressed={cuisine === c} className="w-16 shrink-0" onClick={() => setCuisine(cuisine === c ? '' : c)}>
                <FoodImage name={c} className={`h-16 w-16 rounded-full ${cuisine === c ? 'ring-2 ring-brand ring-offset-2' : ''}`} />
                <span className="mt-1 block truncate text-xs font-semibold text-neutral-600">{c}</span>
              </button>
            ))}
          </div>
        </section>
      )}

      <h2 id="all" className="text-lg font-extrabold">Restaurants near you</h2>
      <SourceTag source={list.data?.source} />
      {list.isLoading && <Loading />}
      {list.error && <ErrorNote error={list.error} retry={() => list.refetch()} />}
      {list.data && !shown.length && <p className="text-sm text-neutral-500">{all.length ? 'No restaurants match that.' : 'No restaurants are open near you right now.'}</p>}
      <div className="grid grid-cols-2 gap-x-3 gap-y-5">{shown.map((r) => <Card key={r.id} r={r} />)}</div>
    </Phone>
  )
}
