import { Link } from 'react-router-dom'
import { useAppState } from '../api/client'
import { DropBanner, Loading, Phone, SimTag, SourceTag } from '../components/ui'
import { RestaurantRow } from './Home'

export function DropRestaurants() {
  const { data } = useAppState()
  if (!data) return <Phone title="Drop"><Loading /></Phone>
  const drop = data.drop
  if (!drop || drop.status !== 'open')
    return (
      <Phone title={<b>Drop closed</b>}>
        <p className="card text-sm">This drop window has closed. Orders already placed keep their benefits.</p>
        <Link className="btn block" to="/">Back to home</Link>
      </Phone>
    )
  return (
    <Phone title={<b>Pick your own restaurant</b>}>
      <DropBanner compact />
      <SourceTag source={drop.source} />
      {drop.restaurants.map((r) => (
        <RestaurantRow key={r.id} to={`/r/${r.id}`} r={{ ...r, eta: r.solo_eta_min }} extra={
          <div className="mt-1 space-y-1">
            <span className="mr-1 rounded-md bg-brand px-1.5 py-0.5 text-[10px] font-bold text-white">Wing Drop</span>
            <SimTag>Kitchen ready for drop orders (simulated)</SimTag>
          </div>
        } />
      ))}
    </Phone>
  )
}
