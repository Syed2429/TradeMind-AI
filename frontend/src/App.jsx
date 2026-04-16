import { Bot, ClipboardList, LayoutDashboard, TerminalSquare } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { BrowserRouter, NavLink, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom'

import AIChat from './components/AIChat'
import Dashboard from './components/Dashboard'
import LogViewer from './components/LogViewer'
import OrderHistory from './components/OrderHistory'
import { useStore } from './store/useStore'

const TOUR_STORAGE_KEY = 'trademind_onboarding_seen_v1'

const TOUR_STEPS = [
  {
    id: 'dashboard',
    route: '/dashboard',
    target: 'nav-dashboard',
    title: 'Dashboard Overview',
    body: 'Monitor balance, risk exposure, and performance timeline in one place.',
  },
  {
    id: 'orders',
    route: '/orders',
    target: 'nav-orders',
    title: 'Orders Workspace',
    body: 'Review, filter, cancel open orders, and export history for reporting.',
  },
  {
    id: 'ai-chat',
    route: '/ai-chat',
    target: 'nav-ai-chat',
    title: 'AI Trading Assistant',
    body: 'Ask contextual trading questions and export insights for your demo notes.',
  },
  {
    id: 'logs',
    route: '/logs',
    target: 'nav-logs',
    title: 'Live Logs',
    body: 'Show operational transparency with real-time backend and execution logs.',
  },
]

function OrdersPage() {
  return (
    <OrderHistory />
  )
}

function LogsPage() {
  return (
    <LogViewer />
  )
}

function AppShell() {
  const balance = useStore((state) => state.balance)
  const navigate = useNavigate()
  const location = useLocation()
  const [tourOpen, setTourOpen] = useState(false)
  const [tourIndex, setTourIndex] = useState(0)

  const currentStep = TOUR_STEPS[tourIndex]
  const currentTarget = currentStep?.target

  useEffect(() => {
    const seenTour = window.localStorage.getItem(TOUR_STORAGE_KEY)
    if (!seenTour) {
      setTourOpen(true)
      setTourIndex(0)
    }
  }, [])

  useEffect(() => {
    if (!tourOpen || !currentStep) {
      return
    }

    if (location.pathname !== currentStep.route) {
      navigate(currentStep.route)
    }
  }, [tourOpen, currentStep, location.pathname, navigate])

  const stepProgress = useMemo(() => `${tourIndex + 1} / ${TOUR_STEPS.length}`, [tourIndex])

  const closeTour = () => {
    window.localStorage.setItem(TOUR_STORAGE_KEY, 'true')
    setTourOpen(false)
  }

  const restartTour = () => {
    setTourOpen(true)
    setTourIndex(0)
  }

  const nextStep = () => {
    if (tourIndex >= TOUR_STEPS.length - 1) {
      closeTour()
      return
    }
    setTourIndex((prev) => prev + 1)
  }

  const prevStep = () => {
    setTourIndex((prev) => Math.max(0, prev - 1))
  }

  const navItems = [
    { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { to: '/orders', label: 'Orders', icon: ClipboardList },
    { to: '/ai-chat', label: 'AI Chat', icon: Bot },
    { to: '/logs', label: 'Logs', icon: TerminalSquare },
  ]

  return (
    <div className={`app-layout ${tourOpen ? 'tour-active' : ''}`}>
      <aside className={`sidebar card ${tourOpen && currentTarget === 'sidebar' ? 'tour-highlight' : ''}`}>
        <div className="brand">
          <span className="badge">TESTNET</span>
          <h1>TradeMind</h1>
        </div>
        <nav className="nav-links">
          {navItems.map((item) => {
            const Icon = item.icon
            return (
              <NavLink
                key={item.to}
                to={item.to}
                data-tour={`nav-${item.to.replace('/', '')}`}
                className={({ isActive }) =>
                  `nav-link ${isActive ? 'active' : ''} ${tourOpen && currentTarget === `nav-${item.to.replace('/', '')}` ? 'tour-highlight' : ''}`
                }
              >
                <Icon size={16} />
                <span>{item.label}</span>
              </NavLink>
            )
          })}
        </nav>
      </aside>

      <main className="main-panel">
        <header className="header card">
          <div>
            <h2>Control Center</h2>
            <p className="muted">Binance Futures Testnet</p>
          </div>
          <div className="header-actions">
            <button type="button" className="ghost-btn" onClick={restartTour}>
              Tour
            </button>
            <div className="balance-chip mono">
              Balance: {balance ?? '--'} USDT
            </div>
          </div>
        </header>

        <section className="content card">
          <Routes>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/orders" element={<OrdersPage />} />
            <Route path="/ai-chat" element={<AIChat />} />
            <Route path="/logs" element={<LogsPage />} />
          </Routes>
        </section>
      </main>

      {tourOpen && currentStep ? (
        <>
          <div className="tour-overlay" onClick={closeTour} />
          <aside className="tour-card card" role="dialog" aria-live="polite" aria-label="Product onboarding">
            <p className="tour-progress mono">Step {stepProgress}</p>
            <h3>{currentStep.title}</h3>
            <p className="muted">{currentStep.body}</p>
            <div className="tour-actions">
              <button type="button" className="ghost-btn" onClick={closeTour}>Skip</button>
              <button type="button" className="ghost-btn" onClick={prevStep} disabled={tourIndex === 0}>Back</button>
              <button type="button" className="submit-btn" onClick={nextStep}>
                {tourIndex === TOUR_STEPS.length - 1 ? 'Finish' : 'Next'}
              </button>
            </div>
          </aside>
        </>
      ) : null}
    </div>
  )
}

function App() {
  return (
    <BrowserRouter>
      <AppShell />
    </BrowserRouter>
  )
}

export default App
