import { useEffect, useMemo, useState } from 'react'
import { Loader2, X } from 'lucide-react'

import { placeOrder } from '../api/client'

const SYMBOLS = ['BTCUSDT', 'ETHUSDT', 'BNBUSDT']

function OrderPanel({ open, onClose, onPlaced }) {
  const [symbol, setSymbol] = useState('BTCUSDT')
  const [side, setSide] = useState('BUY')
  const [orderType, setOrderType] = useState('MARKET')
  const [quantity, setQuantity] = useState('')
  const [price, setPrice] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [validationError, setValidationError] = useState('')

  useEffect(() => {
    if (!open) {
      setValidationError('')
    }
  }, [open])

  const estimatedCost = useMemo(() => {
    const qty = Number(quantity)
    const prc = Number(price)

    if (!Number.isFinite(qty) || qty <= 0) {
      return '--'
    }

    if (orderType === 'MARKET') {
      return 'market price'
    }

    if (!Number.isFinite(prc) || prc <= 0) {
      return '--'
    }

    return (qty * prc).toFixed(2)
  }, [orderType, price, quantity])

  const validateForm = () => {
    const normalized = symbol.trim().toUpperCase()
    if (!normalized) {
      return 'Symbol is required.'
    }

    const symbolPattern = /^[A-Z0-9]{2,}(USDT|BUSD)$/
    if (!symbolPattern.test(normalized)) {
      return 'Symbol must be uppercase and end with USDT or BUSD.'
    }

    const qty = Number(quantity)
    if (!Number.isFinite(qty) || qty <= 0) {
      return 'Quantity must be greater than 0.'
    }

    if (orderType === 'LIMIT') {
      const prc = Number(price)
      if (!Number.isFinite(prc) || prc <= 0) {
        return 'Price must be greater than 0 for LIMIT orders.'
      }
    }

    return null
  }

  const handleSubmit = async (event) => {
    event.preventDefault()

    const errorMessage = validateForm()
    if (errorMessage) {
      setValidationError(errorMessage)
      onPlaced?.({ type: 'error', message: errorMessage })
      return
    }

    setValidationError('')
    setIsSubmitting(true)

    try {
      const payload = {
        symbol: symbol.trim().toUpperCase(),
        side,
        type: orderType,
        quantity: Number(quantity),
      }

      if (orderType === 'LIMIT') {
        payload.price = Number(price)
      }

      const result = await placeOrder(payload)
      onPlaced?.({ type: 'success', message: `Order placed! ID: ${result.orderId}` })
      onClose()
    } catch (error) {
      onPlaced?.({ type: 'error', message: error.message || 'Order failed' })
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <>
      <div className={`order-panel-overlay ${open ? 'show' : ''}`} onClick={onClose} />
      <aside className={`order-panel ${open ? 'open' : ''}`} aria-hidden={!open}>
        <header className="order-panel-header">
          <h3>Place Order</h3>
          <button type="button" className="icon-button" onClick={onClose}>
            <X size={16} />
          </button>
        </header>

        <form className="order-form" onSubmit={handleSubmit}>
          <label>
            Symbol
            <input
              list="symbol-suggestions"
              type="text"
              value={symbol}
              onChange={(event) => setSymbol(event.target.value.toUpperCase())}
              placeholder="BTCUSDT"
              autoComplete="off"
            />
            <datalist id="symbol-suggestions">
              {SYMBOLS.map((item) => (
                <option key={item} value={item} />
              ))}
            </datalist>
          </label>

          <div>
            <span className="field-label">Side</span>
            <div className="segmented">
              {['BUY', 'SELL'].map((option) => (
                <button
                  key={option}
                  type="button"
                  className={`segment-btn ${side === option ? `active ${option.toLowerCase()}` : ''}`}
                  onClick={() => setSide(option)}
                >
                  {option}
                </button>
              ))}
            </div>
          </div>

          <div>
            <span className="field-label">Order Type</span>
            <div className="segmented">
              {['MARKET', 'LIMIT'].map((option) => (
                <button
                  key={option}
                  type="button"
                  className={`segment-btn ${orderType === option ? 'active blue' : ''}`}
                  onClick={() => setOrderType(option)}
                >
                  {option}
                </button>
              ))}
            </div>
          </div>

          <label>
            Quantity
            <input
              type="number"
              min="0"
              step="any"
              value={quantity}
              onChange={(event) => setQuantity(event.target.value)}
              placeholder="0.001"
            />
          </label>

          <label>
            Price
            <input
              type="number"
              min="0"
              step="any"
              value={price}
              onChange={(event) => setPrice(event.target.value)}
              placeholder="42000"
              disabled={orderType === 'MARKET'}
            />
          </label>

          <div className="order-preview mono">
            <p>Order Preview</p>
            <strong>
              Estimated cost:{' '}
              {estimatedCost === 'market price' ? 'market price' : estimatedCost === '--' ? '--' : `${estimatedCost} USDT`}
            </strong>
          </div>

          {validationError ? <p className="error-text">{validationError}</p> : null}

          <button type="submit" className="submit-btn" disabled={isSubmitting}>
            {isSubmitting ? <Loader2 size={16} className="spin" /> : null}
            {isSubmitting ? 'Submitting...' : 'Place Order'}
          </button>
        </form>
      </aside>
    </>
  )
}

export default OrderPanel
