import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Route, Routes } from 'react-router-dom'
import { useAppState, useServerEvents } from '../api/client'
import { Phone, PrototypeBadge, ToastProvider } from '../components/ui'
import '../index.css'
import { DemoPanel } from '../ops/DemoPanel'
import { OpsView } from '../ops/OpsView'
import { Cart } from '../screens/Cart'
import { DropRestaurants } from '../screens/DropRestaurants'
import { Friends } from '../screens/Friends'
import { Guide } from '../screens/Guide'
import { Home } from '../screens/Home'
import { Join } from '../screens/Join'
import { MenuScreen } from '../screens/MenuScreen'
import { Payment } from '../screens/Payment'
import { Bolt, EatRight, Reorder, Store99 } from '../screens/Tabs'
import { Savings, Tracking } from '../screens/Tracking'

function App() {
  useServerEvents()
  const { isError } = useAppState()
  return (
    <>
      <PrototypeBadge />
      {isError && <p className="bg-red-700 p-2 text-center text-sm font-bold text-white">Backend not reachable. Run `make dev`.</p>}
      <Routes>
        <Route path="/" element={<Guide />} />
        <Route path="/app" element={<Home />} />
        <Route path="/drop" element={<DropRestaurants />} />
        <Route path="/r/:rid" element={<MenuScreen />} />
        <Route path="/cart" element={<Cart />} />
        <Route path="/pay" element={<Payment />} />
        <Route path="/track/:id" element={<Tracking />} />
        <Route path="/bolt" element={<Bolt />} />
        <Route path="/99" element={<Store99 />} />
        <Route path="/eatright" element={<EatRight />} />
        <Route path="/reorder" element={<Reorder />} />
        <Route path="/savings" element={<Savings />} />
        <Route path="/friends/:code" element={<Friends />} />
        <Route path="/join/:code" element={<Join />} />
        <Route path="/ops" element={<OpsView />} />
        <Route path="/guide" element={<Guide />} />
        <Route path="/demo" element={<DemoPanel />} />
        <Route path="*" element={<Phone title={<b>Not found</b>}><Link className="btn block" to="/app">Back to home</Link></Phone>} />
      </Routes>
    </>
  )
}

const client = new QueryClient({ defaultOptions: { queries: { refetchOnWindowFocus: false } } })
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <ToastProvider><BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><App /></BrowserRouter></ToastProvider>
    </QueryClientProvider>
  </StrictMode>,
)
