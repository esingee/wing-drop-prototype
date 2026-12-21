import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, ApiError, CartLine, CartState, Menu, useAppState } from '../api/client'
import { MenuView } from '../components/Menu'
import { DropBanner, inr, Phone, Rating, useToast } from '../components/ui'

export const useCart = () => useQuery({ queryKey: ['cart'], queryFn: () => api<CartState>('/cart'), retry: false, staleTime: 0 })

export function useChangeCart() {
  const qc = useQueryClient()
  const toast = useToast()
  return useMutation({
    mutationFn: async (v: { restaurant_id: string; restaurant_name?: string; line: CartLine; delta: number; replace?: boolean; confirm_empty?: boolean }) => {
      try {
        return await api<CartState>('/cart/items', v)
      } catch (e) {
        // Swiggy only empties a cart through a separate call, so the last item needs an explicit yes.
        if (e instanceof ApiError && e.detail.need === 'confirm_empty' && confirm(e.message)) return api<CartState>('/cart/items', { ...v, confirm_empty: true })
        throw e
      }
    },
    onSuccess: (cart) => { qc.setQueryData(['cart'], cart); if (cart.cart.issue) toast(cart.cart.issue) },
    onError: (e) => { if (!(e instanceof ApiError && (e.detail.need === 'replace' || e.detail.need === 'confirm_empty'))) toast(e.message) },
  })
}

export function MenuScreen() {
  const { rid = '' } = useParams()
  const { data: state } = useAppState()
  const cart = useCart()
  const change = useChangeCart()
  const [pending, setPending] = useState<{ line: CartLine; message: string } | null>(null)
  const info = useQuery({ queryKey: ['menu', rid, 1], queryFn: () => api<Menu>(`/restaurants/${rid}/menu?page=1`) }).data
  const name = info?.restaurant_name
  const inDrop = state?.drop?.status === 'open' && state.drop.restaurants.some((r) => r.id === rid)

  const add = (line: CartLine, replace = false) =>
    change.mutate({ restaurant_id: rid, restaurant_name: name, line, delta: 1, replace }, {
      onSuccess: () => setPending(null),
      onError: (e) => { if (e instanceof ApiError && e.detail.need === 'replace') setPending({ line, message: e.message }) },
    })

  const items = cart.data?.cart.items ?? []
  const here = cart.data?.cart.restaurant_id === rid && items.length > 0
  return (
    <Phone title={<p className="truncate font-extrabold">{name ?? 'Menu'}</p>} footer={
      <div>
        <p className="mb-2 text-center text-xs font-bold text-brand">{inDrop ? 'Drop order · no minimum' : 'Solo order'}</p>
        {here ? (
          <Link className="btn-green flex justify-between" to="/cart">
            <span>{items.reduce((n, i) => n + i.line.quantity, 0)} item(s) added · {inr(cart.data!.cart.item_total)}</span><span>View cart →</span>
          </Link>
        ) : null}
      </div>
    }>
      {info && (
        <div className="rounded-3xl bg-gradient-to-b from-white to-neutral-100 pb-1">
          <div className="card !rounded-2xl">
            <h1 className="text-xl font-extrabold">{info.restaurant_name}</h1>
            <Rating value={info.rating} extra={[info.total_ratings, info.cost_for_two].filter(Boolean).join(' • ')} />
            <p className="truncate text-[13px] font-semibold text-brand underline">{info.cuisines.join(', ')}</p>
            {(info.area || info.delivery_time_min) && <p className="text-xs text-neutral-500">{[info.area, info.delivery_time_min && `${info.delivery_time_min} mins`].filter(Boolean).join(' • ')}</p>}
          </div>
        </div>
      )}
      <DropBanner compact />
      <MenuView rid={rid} busy={change.isPending} onAdd={(_, line) => add(line)} />
      {pending && (
        <div className="fixed inset-0 z-40 grid place-items-center bg-black/50 p-6">
          <div className="card max-w-xs text-sm">
            <p>{pending.message} Replace them?</p>
            <div className="mt-3 flex gap-2">
              <button className="btn-ghost flex-1" onClick={() => setPending(null)}>Keep cart</button>
              <button className="btn flex-1" onClick={() => add(pending.line, true)}>Replace</button>
            </div>
          </div>
        </div>
      )}
    </Phone>
  )
}
