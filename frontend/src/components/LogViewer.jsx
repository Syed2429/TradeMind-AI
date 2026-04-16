import { useEffect, useMemo, useRef, useState } from 'react'

import apiClient from '../api/client'

const MAX_LINES = 500
const LEVEL_OPTIONS = ['All', 'DEBUG', 'INFO', 'WARN', 'ERROR']

const LINE_REGEX = /^\[(?<timestamp>[^\]]+)\]\s+\[(?<level>[^\]]+)\]\s+\[(?<module>[^\]]+)\]\s+-\s+(?<message>.*)$/

function parseRawLine(raw) {
  const match = raw.match(LINE_REGEX)
  if (!match || !match.groups) {
    return {
      timestamp: '',
      level: 'INFO',
      module: 'unknown',
      message: raw,
      raw,
    }
  }

  return {
    timestamp: match.groups.timestamp,
    level: String(match.groups.level || 'INFO').trim().toUpperCase().replace('WARNING', 'WARN'),
    module: match.groups.module,
    message: match.groups.message,
    raw,
  }
}

function normalizeIncomingLine(line) {
  const normalizedLevel = String(line.level || 'INFO').toUpperCase().replace('WARNING', 'WARN')

  if (typeof line === 'string') {
    return parseRawLine(line)
  }

  return {
    timestamp: line.timestamp || '',
    level: normalizedLevel,
    module: line.module || 'unknown',
    message: line.message || line.raw || '',
    raw: line.raw || `${line.timestamp || ''} ${line.message || ''}`.trim(),
  }
}

function LogViewer() {
  const [lines, setLines] = useState([])
  const [autoScroll, setAutoScroll] = useState(true)
  const [levelFilter, setLevelFilter] = useState('All')
  const [error, setError] = useState('')
  const [isLoading, setIsLoading] = useState(false)

  const containerRef = useRef(null)

  useEffect(() => {
    let closed = false
    let eventSource

    const loadHistory = async () => {
      setIsLoading(true)
      setError('')
      try {
        const response = await apiClient.get('/logs/history', {
          params: { lines: 100 },
        })

        if (closed) {
          return
        }

        const historyLines = Array.isArray(response?.data?.lines)
          ? response.data.lines.map(normalizeIncomingLine)
          : []

        setLines(historyLines.slice(-MAX_LINES))
      } catch (nextError) {
        if (!closed) {
          setError(nextError.message || 'Failed to load log history')
        }
      } finally {
        if (!closed) {
          setIsLoading(false)
        }
      }
    }

    const connectStream = () => {
      eventSource = new EventSource('/api/logs/stream')

      eventSource.onmessage = (event) => {
        const parsed = normalizeIncomingLine(event.data)
        setLines((prev) => [...prev.slice(-(MAX_LINES - 1)), parsed])
      }

      eventSource.onerror = () => {
        setError('Log stream disconnected. Reconnecting...')
      }
    }

    loadHistory()
    connectStream()

    return () => {
      closed = true
      if (eventSource) {
        eventSource.close()
      }
    }
  }, [])

  const visibleLines = useMemo(() => {
    if (levelFilter === 'All') {
      return lines
    }

    return lines.filter((line) => line.level === levelFilter)
  }, [levelFilter, lines])

  useEffect(() => {
    if (!autoScroll) {
      return
    }

    if (!containerRef.current) {
      return
    }

    containerRef.current.scrollTop = containerRef.current.scrollHeight
  }, [autoScroll, visibleLines])

  return (
    <section className="log-viewer-shell">
      <div className="log-controls">
        <button type="button" onClick={() => setLines([])}>Clear</button>

        <button type="button" onClick={() => setAutoScroll((prev) => !prev)}>
          Auto-scroll {autoScroll ? 'ON' : 'OFF'}
        </button>

        <label>
          Level
          <select value={levelFilter} onChange={(event) => setLevelFilter(event.target.value)}>
            {LEVEL_OPTIONS.map((item) => (
              <option key={item} value={item}>{item}</option>
            ))}
          </select>
        </label>
      </div>

      {error ? <p className="error-text">{error}</p> : null}

      <div className="terminal-wrap mono" ref={containerRef}>
        {isLoading ? (
          <p className="terminal-line debug">Loading log history...</p>
        ) : visibleLines.length === 0 ? (
          <p className="terminal-line debug">No log lines</p>
        ) : (
          visibleLines.map((line, index) => {
            const levelClass = String(line.level || 'INFO').toLowerCase().replace('warn', 'warning')
            return (
              <p key={`${line.timestamp}-${line.module}-${index}`} className={`terminal-line ${levelClass}`}>
                {line.raw || `${line.timestamp} ${line.level} ${line.message}`}
              </p>
            )
          })
        )}
      </div>
    </section>
  )
}

export default LogViewer
