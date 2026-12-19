import { useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { api, CartLine, Menu, MenuItem, Source } from '../api/client'
import { ErrorNote, inr, Loading, SourceTag, useToast } from './ui'

export const plainLine = (id: string): CartLine => ({ menu_item_id: id, quantity: 1, variants: [], addons: [] })

/** Menu browsing shared by the student app and the friend web page. */
export function MenuView({ rid, onAdd, busy }: { rid: string; onAdd: (item: MenuItem, line: CartLine, unit: number) => void; busy?: boolean }) {
  const [page, setPage] = useState(1)
  const [pages, setPages] = useState<Menu[]>([])
  const [query, setQuery] = useState('')
  const [term, setTerm] = useState('')
  const [custom, setCustom] = useState<MenuItem | null>(null)
  const toast = useToast()

  const menu = useQuery({ queryKey: ['menu', rid, page], queryFn: () => api<Menu>(`/restaurants/${rid}/menu?page=${page}`) })
  useEffect(() => { if (menu.data) setPages((p) => [...p.filter((m) => m.page !== menu.data.page), menu.data]) }, [menu.data])
  useEffect(() => { const t = setTimeout(() => setTerm(query.trim()), 350); return () => clearTimeout(t) }, [query])
  const found = useQuery({
    queryKey: ['search', rid, term], enabled: !!term,
    queryFn: () => api<{ items: MenuItem[]; source: Source }>(`/restaurants/${rid}/search?q=${encodeURIComponent(term)}`),
  })

  async function pick(item: MenuItem) {
    if (!item.has_variants && !item.has_addons) return onAdd(item, plainLine(item.id), item.price)
    // Variant and add-on IDs only come from search_menu.
    try {
      const res = await api<{ items: MenuItem[] }>(`/restaurants/${rid}/search?q=${encodeURIComponent(item.name)}`)
      const detail = res.items.find((i) => i.id === item.id)
      if (!detail) return toast('Options for this item are not available right now')
      setCustom(detail)
    } catch (e) { toast((e as Error).message) }
  }

  const row = (item: MenuItem) => (
    <li key={item.id} className="flex items-center gap-3 border-b border-neutral-100 py-3">
      <span className={`h-3 w-3 shrink-0 rounded-sm border-2 ${item.is_veg ? 'border-green-600 bg-green-600/30' : 'border-red-700 bg-red-700/30'}`} />
      <div className="min-w-0 flex-1">
        <p className="text-sm font-semibold">{item.name}</p>
        <p className="text-xs text-neutral-500">{inr(item.price)}{(item.has_variants || item.has_addons) && ' · customisable'}</p>
      </div>
      <button className="btn-sm text-brand" aria-label={`Add ${item.name}`} disabled={!item.in_stock || busy} onClick={() => pick(item)}>
        {item.in_stock ? 'ADD +' : 'Sold out'}
      </button>
    </li>
  )

  return (
    <>
      <input className="input" placeholder="Search this menu" value={query} onChange={(e) => setQuery(e.target.value)} />
      <SourceTag source={term ? found.data?.source : menu.data?.source} />
      {term ? (
        found.isLoading ? <Loading label="Searching…" /> : found.data?.items.length ? <ul>{found.data.items.map(row)}</ul>
          : <p className="py-6 text-center text-sm text-neutral-500">Nothing on this menu matches “{term}”.</p>
      ) : (
        <>
          {pages.sort((a, b) => a.page - b.page).flatMap((m) => m.categories).map((c) => (
            <section key={c.title}>
              <h3 className="pt-3 text-sm font-extrabold">{c.title}</h3>
              <ul>{c.items.map(row)}</ul>
            </section>
          ))}
          {menu.isLoading && <Loading label="Loading menu…" />}
          {menu.error && <ErrorNote error={menu.error} retry={() => menu.refetch()} />}
          {menu.data?.has_more && <button className="btn-ghost w-full" onClick={() => setPage(page + 1)}>Load more</button>}
        </>
      )}
      {custom && <Options item={custom} onClose={() => setCustom(null)} onAdd={(line, unit) => { onAdd(custom, line, unit); setCustom(null) }} />}
    </>
  )
}

function Options({ item, onClose, onAdd }: { item: MenuItem; onClose: () => void; onAdd: (line: CartLine, unit: number) => void }) {
  const [picked, setPicked] = useState<Record<string, string[]>>(() => Object.fromEntries(
    item.variant_groups.map((g) => [g.group_id, [(g.choices.find((c) => c.default) ?? g.choices[0]).id]])))
  const groups = [...item.variant_groups.map((g) => ({ ...g, variant: true })), ...item.addon_groups.map((g) => ({ ...g, variant: false }))]
  const selected = (variant: boolean) => groups.filter((g) => g.variant === variant)
    .flatMap((g) => (picked[g.group_id] ?? []).map((id) => ({ group_id: g.group_id, choice_id: id, quantity: 1 })))
  const price = (variant: boolean) => selected(variant)
    .reduce((t, s) => t + (groups.find((g) => g.group_id === s.group_id)!.choices.find((c) => c.id === s.choice_id)!.price), 0)
  const variantPrice = price(true)
  const base = !item.variant_groups.length || item.price_model === 'additive' ? item.price + variantPrice : variantPrice || item.price
  const total = base + price(false)
  const missing = groups.some((g) => (picked[g.group_id]?.length ?? 0) < g.min)

  const toggle = (group: string, id: string, max: number) => setPicked((p) => {
    const cur = p[group] ?? []
    if (max === 1) return { ...p, [group]: cur[0] === id ? [] : [id] }
    return { ...p, [group]: cur.includes(id) ? cur.filter((x) => x !== id) : cur.length < max ? [...cur, id] : cur }
  })

  return (
    <div className="fixed inset-0 z-40 flex items-end justify-center bg-black/50" onClick={onClose}>
      <div className="max-h-[75vh] w-full max-w-[390px] overflow-y-auto rounded-t-3xl bg-white p-4" onClick={(e) => e.stopPropagation()}>
        <h3 className="font-extrabold">{item.name}</h3>
        {groups.map((g) => (
          <fieldset key={g.group_id} className="mt-3">
            <legend className="text-xs font-bold uppercase text-neutral-500">{g.name} {g.variant ? '' : `(up to ${g.max})`}</legend>
            {g.choices.map((c) => (
              <label key={c.id} className="flex items-center justify-between py-1.5 text-sm">
                <span><input type="checkbox" className="mr-2 accent-(--color-brand)" disabled={!c.in_stock}
                  checked={picked[g.group_id]?.includes(c.id) ?? false} onChange={() => toggle(g.group_id, c.id, g.max)} />{c.name}</span>
                <span className="text-neutral-500">{c.price ? `+${inr(c.price)}` : ''}</span>
              </label>
            ))}
          </fieldset>
        ))}
        <button className="btn mt-4 w-full" disabled={missing}
          onClick={() => onAdd({ menu_item_id: item.id, quantity: 1, variant_format: item.variant_format, variants: selected(true), addons: selected(false) }, total)}>
          Add item · {inr(total)}
        </button>
      </div>
    </div>
  )
}
