import { useEffect, useMemo, useState } from 'react'
import { Activity, ArrowDownRight, ArrowUpRight, RefreshCcw, ShieldAlert, Target } from 'lucide-react'
import {
  Area,
  AreaChart,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import {
  getAccountInsights,
  getAccountSummary,
  getOrderHistory,
  getPerformanceTimeline,
} from '../api/client'
import { useStore } from '../store/useStore'
import OrderPanel from './OrderPanel'

function formatHHmm(timestamp) {
  if (!timestamp) {
    return '--:--'
  }

  const date = new Date(Number(timestamp))
  if (Number.isNaN(date.getTime())) {
    return '--:--'
  }

  return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false })
}

function Dashboard() {
  const setOrders = useStore((state) => state.setOrders)
  const setBalance = useStore((state) => state.setBalance)
  const setPositions = useStore((state) => state.setPositions)
  const setLoading = useStore((state) => state.setLoading)
  const setError = useStore((state) => state.setError)

  const orders = useStore((state) => state.orders)
  const balance = useStore((state) => state.balance)
  const positions = useStore((state) => state.positions)
  const isLoading = useStore((state) => state.isLoading)

  const [isPanelOpen, setIsPanelOpen] = useState(false)
  const [toast, setToast] = useState(null)
  const [insights, setInsights] = useState(null)
  const [lastUpdated, setLastUpdated] = useState(null)
  const [performanceSnapshots, setPerformanceSnapshots] = useState([])

  const loadData = async (showToastOnFailure = true) => {
    setLoading(true)
    setError(null)
    try {
      const [summary, history, nextInsights, performance] = await Promise.all([
        getAccountSummary(),
        getOrderHistory(undefined, 100),
        getAccountInsights(),
        getPerformanceTimeline(140),
      ])

      const usdt = summary?.balances?.find((item) => item.asset === 'USDT')
      setBalance(usdt?.availableBalance ?? '0')
      setPositions(summary?.positions ?? [])
      setOrders(history?.orders ?? [])
      setInsights(nextInsights)
      setPerformanceSnapshots(performance?.snapshots ?? [])
      setLastUpdated(new Date())
    } catch (error) {
      setError(error.message)
      if (showToastOnFailure) {
        setToast({ type: 'error', message: error.message || 'Failed to load dashboard data' })
      }
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData(true).catch(() => {})
  }, [setBalance, setError, setLoading, setOrders, setPositions])

  useEffect(() => {
    if (!toast) {
      return
    }

    const timer = setTimeout(() => setToast(null), 3200)
    return () => clearTimeout(timer)
  }, [toast])

  const activePositionsCount = positions.filter((item) => Number(item.positionAmt) !== 0).length

  const ordersToday = useMemo(() => {
    const now = new Date()
    return orders.filter((item) => {
      const orderDate = new Date(Number(item.updateTime || item.time || 0))
      return (
        !Number.isNaN(orderDate.getTime()) &&
        orderDate.getDate() === now.getDate() &&
        orderDate.getMonth() === now.getMonth() &&
        orderDate.getFullYear() === now.getFullYear()
      )
    }).length
  }, [orders])

  const totalUnrealized = useMemo(
    () => positions.reduce((sum, item) => sum + Number(item.unrealizedProfit || 0), 0),
    [positions],
  )

  const chartData = useMemo(() => {
    if (!orders.length) {
      return []
    }

    const sorted = [...orders].sort((a, b) => Number(a.updateTime || a.time || 0) - Number(b.updateTime || b.time || 0))
    const step = sorted.length > 0 ? totalUnrealized / sorted.length : 0
    let cumulative = 0

    return sorted.map((item) => {
      cumulative += step
      return {
        time: formatHHmm(item.updateTime || item.time),
        pnl: Number(cumulative.toFixed(4)),
      }
    })
  }, [orders, totalUnrealized])

  const lineColor = totalUnrealized >= 0 ? 'var(--accent-green)' : 'var(--accent-red)'
  const timelineData = useMemo(
    () => (performanceSnapshots ?? []).map((item) => ({
      t: formatHHmm(item.timestamp),
      balance: Number(item.balance || 0),
    })),
    [performanceSnapshots],
  )
  const latestTimelineBalance = timelineData.length ? timelineData[timelineData.length - 1].balance : null
  const totalExposure = Number(insights?.longExposureNotional || 0) + Number(insights?.shortExposureNotional || 0)
  const longExposurePct = totalExposure > 0
    ? (Number(insights?.longExposureNotional || 0) / totalExposure) * 100
    : 50

  const statusTone =
    insights?.exposureSkew === 'LONG'
      ? 'positive'
      : insights?.exposureSkew === 'SHORT'
        ? 'negative'
        : 'neutral'

  return (
    <section className="dashboard-shell">
      {toast ? (
        <div className={`toast ${toast.type === 'success' ? 'success' : 'error'}`}>
          {toast.message}
        </div>
      ) : null}

      <div className="dashboard-stats">
        <article className="card stat-card">
          <span className="stat-label">
            <Target size={14} />
            USDT Balance
          </span>
          <strong className="mono">{isLoading ? 'Loading...' : (balance ?? '--')}</strong>
        </article>
        <article className="card stat-card">
          <span className="stat-label">
            <Activity size={14} />
            Open Positions
          </span>
          <strong>{isLoading ? '--' : activePositionsCount}</strong>
        </article>
        <article className="card stat-card">
          <span className="stat-label">
            <ShieldAlert size={14} />
            Orders Today
          </span>
          <strong>{isLoading ? '--' : ordersToday}</strong>
        </article>
        <article className="card stat-card">
          <span className="stat-label">
            {Number(insights?.unrealizedPnl || 0) >= 0 ? <ArrowUpRight size={14} /> : <ArrowDownRight size={14} />}
            24h Fill Rate
          </span>
          <strong>{isLoading ? '--' : `${Number(insights?.fillRate24h || 0).toFixed(1)}%`}</strong>
        </article>
      </div>

      <section className="dashboard-secondary-grid">
        <article className="card insight-card">
          <div className="section-head">
            <h3>Exposure Profile</h3>
            <span className={`status-pill ${statusTone}`}>
              {insights?.exposureSkew || 'NEUTRAL'} BIAS
            </span>
          </div>
          <div className="exposure-bar" role="img" aria-label="Long short exposure balance">
            <span style={{ width: `${longExposurePct}%` }} className="long" />
            <span style={{ width: `${100 - longExposurePct}%` }} className="short" />
          </div>
          <div className="exposure-meta mono">
            <span>Long: {Number(insights?.longExposureNotional || 0).toFixed(2)}</span>
            <span>Short: {Number(insights?.shortExposureNotional || 0).toFixed(2)}</span>
          </div>
          <p className="muted insight-foot">
            Top symbol: {insights?.topSymbol || 'N/A'}
          </p>
        </article>

        <article className="card insight-card">
          <div className="section-head">
            <h3>Market Snapshot</h3>
            <button
              type="button"
              className="refresh-btn"
              onClick={() => loadData(false)}
              disabled={isLoading}
            >
              <RefreshCcw size={13} className={isLoading ? 'spin' : ''} />
              Refresh
            </button>
          </div>
          <div className="snapshot-grid mono">
            <div>
              <span className="muted">BTC/USDT</span>
              <strong>{insights?.btcPrice || '--'}</strong>
            </div>
            <div>
              <span className="muted">ETH/USDT</span>
              <strong>{insights?.ethPrice || '--'}</strong>
            </div>
            <div>
              <span className="muted">Open Positions</span>
              <strong>{insights?.activePositions ?? '--'}</strong>
            </div>
            <div>
              <span className="muted">24h Orders</span>
              <strong>{insights?.orders24h ?? '--'}</strong>
            </div>
          </div>
          <p className="muted insight-foot">
            Last updated: {lastUpdated ? lastUpdated.toLocaleTimeString() : '--'}
          </p>
        </article>

        <article className="card insight-card compact-timeline-card">
          <div className="section-head">
            <h3>Balance Timeline</h3>
            <span className="mono timeline-balance">
              {latestTimelineBalance !== null ? latestTimelineBalance.toFixed(2) : '--'}
            </span>
          </div>
          <div className="compact-timeline-wrap">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={timelineData}>
                <XAxis dataKey="t" hide />
                <YAxis hide />
                <Tooltip
                  contentStyle={{
                    background: 'var(--bg-surface)',
                    border: '1px solid var(--border)',
                    borderRadius: '0.75rem',
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="balance"
                  stroke="var(--accent-blue)"
                  strokeWidth={2}
                  fill="url(#timelineFill)"
                />
                <defs>
                  <linearGradient id="timelineFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="var(--accent-blue)" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="var(--accent-blue)" stopOpacity={0.04} />
                  </linearGradient>
                </defs>
              </AreaChart>
            </ResponsiveContainer>
          </div>
          <p className="muted insight-foot">Persisted backend snapshots ({timelineData.length} points)</p>
        </article>
      </section>

      <section className="card chart-card">
        <div className="section-head">
          <h3>Cumulative P&L</h3>
          <span className="mono" style={{ color: lineColor }}>
            {totalUnrealized.toFixed(4)}
          </span>
        </div>
        <div className="chart-wrap">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData}>
              <XAxis dataKey="time" stroke="var(--text-muted)" tickLine={false} axisLine={false} />
              <YAxis stroke="var(--text-muted)" tickLine={false} axisLine={false} />
              <Tooltip
                contentStyle={{
                  background: 'var(--bg-surface)',
                  border: '1px solid var(--border)',
                  borderRadius: '0.75rem',
                }}
                labelStyle={{ color: 'var(--text-muted)' }}
              />
              <Line type="monotone" dataKey="pnl" stroke={lineColor} strokeWidth={2.5} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </section>

      <section className="card positions-card">
        <div className="section-head">
          <h3>Open Positions</h3>
        </div>
        <div className="table-wrap">
          <table className="positions-table">
            <thead>
              <tr>
                <th>Symbol</th>
                <th>Size</th>
                <th>Entry Price</th>
                <th>Unrealized P&amp;L</th>
                <th>Leverage</th>
              </tr>
            </thead>
            <tbody>
              {positions.length === 0 ? (
                <tr>
                  <td colSpan={5} className="empty-row">No active positions</td>
                </tr>
              ) : (
                positions.map((item) => {
                  const pnl = Number(item.unrealizedProfit || 0)
                  return (
                    <tr key={`${item.symbol}-${item.positionAmt}`}>
                      <td>{item.symbol}</td>
                      <td className="mono">{item.positionAmt}</td>
                      <td className="mono">{item.entryPrice}</td>
                      <td className={`mono ${pnl >= 0 ? 'pnl-positive' : 'pnl-negative'}`}>
                        {item.unrealizedProfit}
                      </td>
                      <td>{item.leverage}x</td>
                    </tr>
                  )
                })
              )}
            </tbody>
          </table>
        </div>
      </section>

      <button
        type="button"
        className="floating-order-btn"
        onClick={() => setIsPanelOpen(true)}
      >
        Place Order
      </button>

      <OrderPanel
        open={isPanelOpen}
        onClose={() => setIsPanelOpen(false)}
        onPlaced={(nextToast) => {
          setToast(nextToast)
          if (nextToast?.type === 'success') {
            Promise.all([
              getOrderHistory(undefined, 100),
              getAccountInsights(),
              getPerformanceTimeline(140),
            ])
              .then(([history, nextInsights, performance]) => {
                setOrders(history?.orders ?? [])
                setInsights(nextInsights)
                setPerformanceSnapshots(performance?.snapshots ?? [])
                setLastUpdated(new Date())
              })
              .catch(() => {})
          }
        }}
      />
    </section>
  )
}

export default Dashboard
