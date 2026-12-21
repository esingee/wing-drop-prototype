import { useQueries, useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api, Menu, MenuItem, Order, Restaurant, Source, useAppState } from '../api/client'
import { BottomNav } from '../components/BottomNav'
import { clockTime, ErrorNote, FoodImage, inr, Loading, Phone, Rating, SourceTag, VegMark } from '../components/ui'

const useRestaurants = () => {
  const { data } = useAppState()
  return useQuery({ queryKey: ['restaurants', data?.swiggy.mode, data?.delivery.address_id], enabled: !!data, retry: false,
    queryFn: () => api<{ items: Restaurant[]; source: Source }>('/restaurants') })
}

function Tab({ title, subtitle, children }: { title: string; subtitle: string; children: React.ReactNode }) {
  return (
    <Phone back={false} footer={<BottomNav />} title={<><p className="text-base font-extrabold">{title}</p><p className="text-xs text-neutral-500">{subtitle}</p></>}>
      {children}
    </Phone>
  )
}

export function Bolt() {
  const list = useRestaurants()
  const fastest = [...(list.data?.items ?? [])].filter((r) => r.delivery_time_min).sort((a, b) => a.delivery_time_min! - b.delivery_time_min!).slice(0, 5)
  return (
    <Tab title="Bolt" subtitle="Fastest near you">
      <SourceTag source={list.data?.source} />
      {list.isLoading && <Loading />}
      {list.error && <ErrorNote error={list.error} retry={() => list.refetch()} />}
      {fastest.map((r) => (
        <Link key={r.id} to={`/r/${r.id}`} className="flex gap-3">
          <FoodImage src={r.image_url} name={`${r.name} ${r.cuisines.join(' ')}`} className="h-24 w-24 shrink-0 rounded-2xl" />
          <div className="min-w-0 py-1">
            <p className="truncate font-extrabold">{r.name}</p>
            <Rating value={r.avg_rating} extra={`${r.delivery_time_min} mins`} />
            <p className="truncate text-xs text-neutral-500">{r.cuisines.join(', ')}</p>
          </div>
        </Link>
      ))}
    </Tab>
  )
}

/** Dishes from the nearest few menus that pass a filter. */
function Dishes({ keep, empty }: { keep: (i: MenuItem) => boolean; empty: string }) {
  const list = useRestaurants()
  const menus = useQueries({ queries: (list.data?.items ?? []).slice(0, 6).map((r) => ({
    queryKey: ['menu', r.id, 1], queryFn: () => api<Menu>(`/restaurants/${r.id}/menu?page=1`), retry: false })) })
  const dishes = menus.flatMap((m) => m.data ? m.data.categories.flatMap((c) => c.items).filter((i) => i.in_stock && keep(i))
    .map((item) => ({ item, menu: m.data! })) : [])
  const loading = list.isLoading || menus.some((m) => m.isLoading)
  return (
    <>
      <SourceTag source={list.data?.source} />
      {list.error && <ErrorNote error={list.error} retry={() => list.refetch()} />}
      {!loading && list.data && !dishes.length && <p className="text-sm text-neutral-500">{empty}</p>}
      <div className="grid grid-cols-2 gap-x-3 gap-y-5">
        {dishes.map(({ item, menu }) => (
          <Link key={`${menu.restaurant_id}-${item.id}`} to={`/r/${menu.restaurant_id}`} className="min-w-0">
            <FoodImage src={item.image_url} name={item.name} className="aspect-square w-full rounded-2xl" />
            <div className="mt-2 flex items-center gap-1.5"><VegMark veg={item.is_veg} /><span className="truncate text-sm font-bold">{item.name}</span></div>
            <p className="text-sm font-extrabold">{inr(item.price)}</p>
            <p className="truncate text-xs text-neutral-500">{menu.restaurant_name}</p>
          </Link>
        ))}
      </div>
      {loading && <Loading />}
    </>
  )
}

export const Store99 = () => (
  <Tab title="99 Store" subtitle="Dishes at ₹99 or less">
    <Dishes keep={(i) => i.price > 0 && i.price <= 99} empty="Nothing under ₹99 nearby right now." />
  </Tab>
)

// Swiggy MCP has no nutrition data, so this goes by dish name.
const LIGHT = /steamed|idli|dosa|curd|salad|grilled|dal\b|sprout|oats|fruit/i

export const EatRight = () => (
  <Tab title="EatRight" subtitle="Lighter picks, chosen by dish name">
    <Dishes keep={(i) => LIGHT.test(i.name)} empty="No lighter picks nearby right now." />
  </Tab>
)

export function Reorder() {
  const orders = useQuery({ queryKey: ['order', 'mine'], queryFn: () => api<Order[]>('/orders') })
  return (
    <Tab title="Reorder" subtitle="Your past orders">
      {orders.isLoading && <Loading />}
      {orders.error && <ErrorNote error={orders.error} retry={() => orders.refetch()} />}
      {orders.data?.length === 0 && <p className="text-sm text-neutral-500">No orders yet.</p>}
      {orders.data?.map((o) => (
        <div key={o.id} className="card text-sm">
          <p className="font-extrabold">{o.restaurant_name}</p>
          <p className="text-neutral-500">{o.items.map((i) => `${i.quantity} × ${i.name}`).join(', ')}</p>
          <p className="mt-1 text-xs text-neutral-500">{clockTime(o.placed_at)} · {inr(o.total)} (simulated)</p>
          <div className="mt-3 grid grid-cols-2 gap-2">
            <Link className="btn-sm text-center" to={`/track/${o.id}`}>Track</Link>
            <Link className="btn-sm text-center !text-brand" to={`/r/${o.restaurant_id}`}>Order again</Link>
          </div>
        </div>
      ))}
    </Tab>
  )
}
