import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'

export type Source = 'live' | 'fixture' | 'fallback' | 'unavailable' | 'simulated'
export type Selection = { group_id: string; choice_id: string; quantity: number }
export type CartLine = { menu_item_id: string; quantity: number; variant_format?: string | null; variants: Selection[]; addons: Selection[] }
export type Choice = { id: string; name: string; price: number; default: boolean; in_stock: boolean }
export type OptionGroup = { group_id: string; name: string; min: number; max: number; choices: Choice[] }
export type MenuItem = { id: string; name: string; price: number; description?: string; is_veg?: boolean; image_url?: string; is_bestseller?: boolean; in_stock: boolean; has_variants: boolean; has_addons: boolean; variant_format?: string; price_model?: string; variant_groups: OptionGroup[]; addon_groups: OptionGroup[] }
export type Menu = { restaurant_id: string; restaurant_name: string; rating?: number; total_ratings?: string; cost_for_two?: string; cuisines: string[]; area?: string; delivery_time_min?: number; categories: { title: string; items: MenuItem[] }[]; page: number; has_more: boolean; source: Source }
export type Restaurant = { id: string; name: string; cuisines: string[]; avg_rating?: number; delivery_time_min?: number; distance_km?: number; area?: string; image_url?: string }
export type DropRestaurant = { id: string; name: string; cuisines: string[]; rating?: number; image_url?: string; area?: string; solo_eta_min: number; prep_time_min: number; distance_km: number; kitchen_load_pct: number; min_order_inr: number }
export type Quote = { in_drop: boolean; restaurant_min: number; min_order_waived: number; min_order_shortfall: number; small_order_fee: number; small_order_fee_waived: number; delivery_fee: number; swiggy_one_student: boolean; savings: number }
export type CartState = { cart: { restaurant_id?: string; restaurant_name?: string; items: { line: CartLine; name: string; total: number; original?: number | null }[]; item_total: number; delivery_charge: number; taxes_and_charges: number; to_pay: number; issue?: string }; source: Source; quote: Quote; pay_total: number; over_cap: boolean; cap: number }
export type Order = { id: string; persona: string; persona_id: string; demo_friend: boolean; restaurant_id: string; restaurant_name: string; items: { name: string; quantity: number; total: number }[]; total: number; quote: Quote; placed_at: string; arrive_at?: string; drop_id?: string }
export type OrderView = Order & { step: number; waiting_for_window: boolean; closes_at?: string; others: number; rider?: { name: string; carrying: number; route: string[]; eta_min: number } }
export type Economics = { c: number; b: number; f: number; n: number; orders: number; trips: number; saving_per_order: number | null; passes: boolean; break_even_n: number | null }
export type Batch = { id: string; rider: string; order_ids: string[]; route_names: string[]; eta_min: number; eta_delta_min: number; max_extra_wait_min: number; friends: number }
export type Drop = { id: string; status: 'open' | 'closed' | 'dispatched' | 'delivered' | 'cancelled'; trigger: string; source: Source; opens_at: string; closes_at: string; restaurants: DropRestaurant[]; forecast_orders: number; joined: number; orders: Order[]; fees_waived: number; absorbed: number; economics: Economics }
export type AppState = {
  delivery: { address_id: string | null; label: string }; batches: Batch[]; now: string; speed: number; hostel: { id: string; name: string; entrance_label: string }; drop: Drop | null
  forecast: { hour: number; expected: number; busy: boolean }[]; assumptions: Record<string, number>; economics_idle: Economics
  swiggy: { mode: 'live' | 'fixture'; signed_in: boolean; recorded: boolean; hosted?: boolean; signin?: boolean }; savings: { saved: number; drops: number }
  my_order_id: string | null; group_code: string | null
}
export type Group = { code: string; drop_id: string; open: boolean; closes_at: string | null; members: { persona_id: string; name: string; joined_via: string; demo_friend: boolean; status: 'deciding' | 'ordered'; restaurant?: string; amount: number }[] }

export class ApiError extends Error {
  constructor(public status: number, public detail: { message?: string; need?: string; current?: string }) {
    super(detail.message ?? `Request failed (${status})`)
  }
}

/** On a friend's invite page every call belongs to the host's demo. */
const invite = () => location.pathname.match(/^\/(?:join|friends)\/([A-Za-z0-9]+)/)?.[1]

export async function api<T>(path: string, body?: unknown, method?: string): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method: method ?? (body === undefined ? 'GET' : 'POST'),
    headers: { ...(body === undefined ? {} : { 'Content-Type': 'application/json' }), ...(invite() ? { 'x-invite': invite()! } : {}) },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new ApiError(res.status, data)
  if ((data as { source?: string }).source === 'fallback') window.dispatchEvent(new Event('swiggy-fallback'))
  return data as T
}

export const useAppState = () =>
  useQuery({ queryKey: ['state'], queryFn: () => api<AppState>('/state'), refetchInterval: 2000 })

/** Server push: refresh state, cart and log as soon as anything changes. */
export function useServerEvents() {
  const qc = useQueryClient()
  useEffect(() => {
    const es = new EventSource(invite() ? `/api/events?invite=${invite()}` : '/api/events')
    es.onmessage = (e) => {
      const keys = e.data === 'log' ? ['log'] : e.data === 'cart' ? ['cart'] : ['state', 'group', 'order']
      keys.forEach((k) => qc.invalidateQueries({ queryKey: [k] }))
    }
    return () => es.close()
  }, [qc])
}

/** Simulated time, extrapolated between server updates. */
export function useSimNow(): number {
  const { data, dataUpdatedAt } = useAppState()
  const [, tick] = useState(0)
  useEffect(() => {
    const id = setInterval(() => tick((n) => n + 1), 200)
    return () => clearInterval(id)
  }, [])
  return data ? Date.parse(data.now) + (Date.now() - dataUpdatedAt) * data.speed : 0
}
