import { Link } from 'react-router-dom'
import { useAppState } from '../api/client'
import { BottomNav } from '../components/BottomNav'
import { DropBanner, FoodImage, Loading, Phone, Rating, SimTag, SourceTag } from '../components/ui'

export function DropRestaurants() {
  const { data } = useAppState()
  if (!data) return <Phone title="Drop"><Loading /></Phone>
  const drop = data.drop
  if (!drop || drop.status !== 'open')
    return (
      <Phone back={false} title={<b>Drop</b>} footer={<BottomNav />}>
        <p className="card text-sm">No drop right now.</p>
        <Link className="btn block" to="/app">Browse restaurants</Link>
      </Phone>
    )
  return (
    <Phone title={<b>Pick your restaurant</b>} footer={<BottomNav />}>
      <DropBanner compact />
      <SourceTag source={drop.source} />
      {drop.restaurants.map((r) => (
        <Link key={r.id} to={`/r/${r.id}`} className="flex gap-3 border-b border-neutral-100 pb-4 transition active:scale-[.98]">
          <FoodImage src={r.image_url} name={`${r.name} ${r.cuisines.join(' ')}`} className="h-36 w-28 shrink-0 rounded-2xl shadow-md" />
          <div className="min-w-0 py-1">
            <p className="truncate text-base font-extrabold">{r.name}</p>
            <Rating value={r.rating} extra={`${r.solo_eta_min} mins`} />
            <p className="truncate text-[13px] text-neutral-500">{r.cuisines.join(', ')}</p>
            <div className="mt-2 flex flex-col items-start gap-1">
              <span className="rounded-md bg-brand px-1.5 py-0.5 text-[10px] font-bold text-white">Wing Drop</span>
              <SimTag>Kitchen ready for drop orders (simulated)</SimTag>
            </div>
          </div>
        </Link>
      ))}
    </Phone>
  )
}
