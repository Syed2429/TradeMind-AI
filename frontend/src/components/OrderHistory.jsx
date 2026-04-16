import { Fragment, useEffect, useMemo, useState } from 'react'
import { Download } from 'lucide-react'

import { cancelOrder, getOrderHistory } from '../api/client'

const SYMBOL_OPTIONS = ['All', 'BTCUSDT', 'ETHUSDT']
const SIDE_OPTIONS = ['All', 'BUY', 'SELL']
const STATUS_OPTIONS = ['All', 'FILLED', 'NEW', 'CANCELED']
const PAGE_SIZE = 20
const ALL_SYMBOLS = ['BTCUSDT', 'ETHUSDT']

const OPEN_STATUSES = new Set(['NEW', 'PARTIALLY_FILLED'])

function formatTime(timestamp) {
  const ts = Number(timestamp)
  if (!Number.isFinite(ts) || ts <= 0) {
    return '--'
  }

  const date = new Date(ts)
  if (Number.isNaN(date.getTime())) {
    return '--'
  }

  const parts = date
    .toLocaleString('en-US', {
      month: 'short',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: false,
    })
    .replace(',', '')

  return parts
}

function toCsvValue(value) {
  const normalized = String(value ?? '')
  if (normalized.includes(',') || normalized.includes('"') || normalized.includes('\n')) {
    return `"${normalized.replace(/"/g, '""')}"`
  }
  return normalized
}

function downloadFile(content, filename, mimeType) {
  const blob = new Blob([content], { type: mimeType })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}

function OrderHistory() {
  const [orders, setOrders] = useState([])
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState('')

  const [symbolFilter, setSymbolFilter] = useState('All')
  const [sideFilter, setSideFilter] = useState('All')
  const [statusFilter, setStatusFilter] = useState('All')

  const [currentPage, setCurrentPage] = useState(1)
  const [expandedRowId, setExpandedRowId] = useState(null)
  const [cancelingId, setCancelingId] = useState(null)

  const loadOrders = async (symbol) => {
    setIsLoading(true)
    setError('')

    try {
      if (symbol === 'All') {
        const results = await Promise.all(ALL_SYMBOLS.map((item) => getOrderHistory(item, 200)))
        const merged = results
          .flatMap((result) => result?.orders ?? [])
          .sort((a, b) => Number(b.updateTime || b.time || 0) - Number(a.updateTime || a.time || 0))

        setOrders(merged)
      } else {
        const history = await getOrderHistory(symbol, 200)
        const sorted = [...(history?.orders ?? [])].sort(
          (a, b) => Number(b.updateTime || b.time || 0) - Number(a.updateTime || a.time || 0),
        )
        setOrders(sorted)
      }
      setCurrentPage(1)
    } catch (nextError) {
      setError(nextError.message || 'Failed to fetch order history')
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    loadOrders(symbolFilter)
  }, [symbolFilter])

  useEffect(() => {
    setCurrentPage(1)
  }, [sideFilter, statusFilter])

  const filteredOrders = useMemo(() => {
    return orders.filter((order) => {
      const sideMatch = sideFilter === 'All' || order.side === sideFilter
      const statusMatch = statusFilter === 'All' || order.status === statusFilter
      return sideMatch && statusMatch
    })
  }, [orders, sideFilter, statusFilter])

  const totalPages = Math.max(1, Math.ceil(filteredOrders.length / PAGE_SIZE))

  const pagedOrders = useMemo(() => {
    const start = (currentPage - 1) * PAGE_SIZE
    return filteredOrders.slice(start, start + PAGE_SIZE)
  }, [currentPage, filteredOrders])

  const onCancelOrder = async (order) => {
    const orderId = Number(order.orderId)
    if (!Number.isFinite(orderId)) {
      setError('Cannot cancel order: invalid order id')
      return
    }

    setCancelingId(orderId)
    setError('')

    try {
      await cancelOrder(orderId, order.symbol)
      await loadOrders(symbolFilter)
    } catch (nextError) {
      setError(nextError.message || 'Failed to cancel order')
    } finally {
      setCancelingId(null)
    }
  }

  const exportJson = () => {
    const filename = `orders-${new Date().toISOString().replace(/[:.]/g, '-')}.json`
    downloadFile(JSON.stringify(filteredOrders, null, 2), filename, 'application/json')
  }

  const exportCsv = () => {
    const header = ['time', 'symbol', 'side', 'type', 'origQty', 'executedQty', 'price', 'avgPrice', 'status', 'orderId']
    const rows = filteredOrders.map((order) => [
      formatTime(order.updateTime || order.time || order.raw?.updateTime || order.raw?.time),
      order.symbol,
      order.side,
      order.type,
      order.origQty || '',
      order.executedQty || '',
      order.price || '',
      order.avgPrice || '',
      order.status || '',
      order.orderId || '',
    ])

    const csv = [header, ...rows]
      .map((row) => row.map(toCsvValue).join(','))
      .join('\n')

    const filename = `orders-${new Date().toISOString().replace(/[:.]/g, '-')}.csv`
    downloadFile(csv, filename, 'text/csv;charset=utf-8;')
  }

  return (
    <section className="order-history-shell">
      <div className="section-head order-head">
        <div>
          <h2>Order History</h2>
          <p className="muted">Total orders: {filteredOrders.length}</p>
        </div>

        <div className="history-filters">
          <label>
            Symbol
            <select value={symbolFilter} onChange={(event) => setSymbolFilter(event.target.value)}>
              {SYMBOL_OPTIONS.map((item) => (
                <option key={item} value={item}>{item}</option>
              ))}
            </select>
          </label>

          <label>
            Side
            <select value={sideFilter} onChange={(event) => setSideFilter(event.target.value)}>
              {SIDE_OPTIONS.map((item) => (
                <option key={item} value={item}>{item}</option>
              ))}
            </select>
          </label>

          <label>
            Status
            <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
              {STATUS_OPTIONS.map((item) => (
                <option key={item} value={item}>{item}</option>
              ))}
            </select>
          </label>

          <button type="button" className="export-btn" onClick={exportCsv} disabled={filteredOrders.length === 0}>
            <Download size={14} />
            Export CSV
          </button>
          <button type="button" className="export-btn" onClick={exportJson} disabled={filteredOrders.length === 0}>
            <Download size={14} />
            Export JSON
          </button>
        </div>
      </div>

      {error ? <p className="error-text">{error}</p> : null}

      <div className="table-wrap">
        <table className="orders-table">
          <thead>
            <tr>
              <th>Time</th>
              <th>Symbol</th>
              <th>Side</th>
              <th>Type</th>
              <th>Qty</th>
              <th>Price / Avg Price</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr>
                <td colSpan={8} className="empty-row">Loading orders...</td>
              </tr>
            ) : pagedOrders.length === 0 ? (
              <tr>
                <td colSpan={8} className="empty-row">No orders found</td>
              </tr>
            ) : (
              pagedOrders.map((order) => {
                const orderId = Number(order.orderId)
                const isExpanded = expandedRowId === orderId
                const isOpen = OPEN_STATUSES.has(order.status)

                return (
                  <Fragment key={order.orderId}>
                    <tr
                      className="order-row"
                      onClick={() => {
                        setExpandedRowId(isExpanded ? null : orderId)
                      }}
                    >
                      <td className="mono">{formatTime(order.updateTime || order.time || order.raw?.updateTime || order.raw?.time)}</td>
                      <td>{order.symbol}</td>
                      <td>
                        <span className={`side-badge ${order.side === 'BUY' ? 'buy' : 'sell'}`}>{order.side}</span>
                      </td>
                      <td>
                        <span className="type-chip">{order.type}</span>
                      </td>
                      <td className="mono">{order.origQty || order.executedQty || '--'}</td>
                      <td className="mono">{order.price || '--'} / {order.avgPrice || '--'}</td>
                      <td>
                        <span className={`status-chip ${String(order.status || '').toLowerCase()}`}>
                          {order.status}
                        </span>
                      </td>
                      <td>
                        {isOpen ? (
                          <button
                            type="button"
                            className="table-action-btn"
                            disabled={cancelingId === orderId}
                            onClick={(event) => {
                              event.stopPropagation()
                              onCancelOrder(order)
                            }}
                          >
                            {cancelingId === orderId ? 'Canceling...' : 'Cancel'}
                          </button>
                        ) : (
                          <span className="muted">-</span>
                        )}
                      </td>
                    </tr>
                    {isExpanded ? (
                      <tr>
                        <td colSpan={8} className="raw-row">
                          <pre className="order-raw mono">
                            {JSON.stringify(order.raw || order, null, 2)}
                          </pre>
                        </td>
                      </tr>
                    ) : null}
                  </Fragment>
                )
              })
            )}
          </tbody>
        </table>
      </div>

      <div className="history-pagination">
        <button
          type="button"
          onClick={() => setCurrentPage((prev) => Math.max(1, prev - 1))}
          disabled={currentPage === 1}
        >
          Previous
        </button>
        <span className="mono">Page {currentPage} / {totalPages}</span>
        <button
          type="button"
          onClick={() => setCurrentPage((prev) => Math.min(totalPages, prev + 1))}
          disabled={currentPage === totalPages}
        >
          Next
        </button>
      </div>
    </section>
  )
}

export default OrderHistory
