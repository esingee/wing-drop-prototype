import { NavLink } from 'react-router-dom'

// One-colour line icons: they take the link's colour (grey, orange when selected).
const TABS = [
  { to: '/app', label: 'Food', icon: <><path d="M3 11h18a9 9 0 0 1-18 0Z" /><path d="M8 7c-1-1.5 1-2.500 0-4M12 7c-1-1.500 1-2.500 0-4M16 7c-1-1.500 1-2.500 0-4" /></> },
  { to: '/drop', label: 'Drop', icon: <path d="M12 3s6.5 7 6.500 11.500a6.500 6.500 0 0 1-13 0C5.500 10 12 3 12 3Z" /> },
  { to: '/bolt', label: 'Bolt', icon: <path d="M13 2 5 13.500h6L10 22l9-12h-6.500L13 2Z" /> },
  { to: '/99', label: '99 Store', icon: <><path d="M4 9h16l-1 11H5L4 9Z" /><path d="M8.500 9V7a3.500 3.500 0 0 1 7 0v2" /><text x="12" y="17.500" textAnchor="middle" fontSize="7.500" fontWeight="800" fill="currentColor" stroke="none">99</text></> },
  { to: '/eatright', label: 'EatRight', icon: <><path d="M5 19C4 10 10 4 20 4c0 10-6 16-15 15Z" /><path d="M5 19c3-5 6-7.500 10-9.500" /></> },
  { to: '/reorder', label: 'Reorder', icon: <><path d="M20 11a8 8 0 0 0-14.500-4.500L4 8.500M4 4v4.500h4.500" /><path d="M4 13a8 8 0 0 0 14.500 4.500L20 15.500M20 20v-4.500h-4.500" /></> },
]

export const BottomNav = () => (
  <nav aria-label="Sections" className="-mx-2 -my-1 grid grid-cols-6 text-center text-[10px] font-bold">
    {TABS.map((t) => (
      <NavLink key={t.to} to={t.to} end className={({ isActive }) => `flex flex-col items-center gap-0.5 ${isActive ? 'text-brand' : 'text-neutral-400'}`}>
        <svg aria-hidden viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">{t.icon}</svg>
        {t.label}
      </NavLink>
    ))}
  </nav>
)
