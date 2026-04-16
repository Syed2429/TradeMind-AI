import { useEffect, useMemo, useRef, useState } from 'react'
import { Bot, Copy, Download, RefreshCcw, SendHorizontal, Sparkles, Trash2 } from 'lucide-react'
import ReactMarkdown from 'react-markdown'

import {
  getAccountSummary,
  getAIStarterPrompts,
  getAIStatus,
  getOrderHistory,
  streamAIChat,
} from '../api/client'

const FALLBACK_QUICK_ACTIONS = [
  'Summarize my current portfolio risk in plain English.',
  'What is my biggest exposure right now and why?',
  'Give me a conservative testnet trade idea with risk limits.',
]

function createWelcomeMessage(modelStatus) {
  const readiness =
    modelStatus?.status === 'ready'
      ? 'Model is online and ready.'
      : 'Model key is missing. Configure GROQ_API_KEY in backend .env.'

  return {
    id: 'welcome',
    role: 'assistant',
    createdAt: Date.now(),
    content:
      `Hello! I'm TradeMind. ${readiness} Ask about your risk, open positions, or execution quality and I'll use your live account context.`,
  }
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

function AIChat() {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [isSending, setIsSending] = useState(false)
  const [modelStatus, setModelStatus] = useState(null)
  const [quickActions, setQuickActions] = useState(FALLBACK_QUICK_ACTIONS)
  const messagesEndRef = useRef(null)

  useEffect(() => {
    let cancelled = false

    const bootstrap = async () => {
      try {
        const [status, prompts] = await Promise.all([
          getAIStatus(),
          getAIStarterPrompts(),
        ])

        if (cancelled) {
          return
        }

        setModelStatus(status)
        if (Array.isArray(prompts) && prompts.length > 0) {
          setQuickActions(prompts)
        }
        setMessages([createWelcomeMessage(status)])
      } catch {
        if (!cancelled) {
          setMessages([createWelcomeMessage(null)])
        }
      }
    }

    bootstrap()

    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const canSend = useMemo(() => input.trim().length > 0 && !isSending, [input, isSending])

  const sendMessage = async (prefilledMessage) => {
    if (isSending) {
      return
    }

    const content = (prefilledMessage ?? input).trim()
    if (!content) {
      return
    }

    const userId = crypto.randomUUID()
    const aiId = crypto.randomUUID()

    setMessages((prev) => [
      ...prev,
      { id: userId, role: 'user', content, createdAt: Date.now() },
      { id: aiId, role: 'assistant', content: '', createdAt: Date.now() },
    ])
    setInput('')
    setIsSending(true)

    try {
      const [summary, history] = await Promise.all([
        getAccountSummary(),
        getOrderHistory(undefined, 20),
      ])
      const usdt = summary?.balances?.find((item) => item.asset === 'USDT')

      const context = {
        balance: usdt?.availableBalance ?? usdt?.balance ?? null,
        positions: summary?.positions ?? [],
        recent_orders: (history?.orders ?? []).slice(0, 5),
        chat_history: messages
          .filter((item) => item.role === 'user' || item.role === 'assistant')
          .filter((item) => item.content && item.id !== 'welcome')
          .slice(-6)
          .map((item) => ({
            role: item.role,
            content: item.content,
          })),
      }

      const response = await streamAIChat(content, context)
      if (!response.body) {
        throw new Error('Streaming is not supported by this browser.')
      }

      const reader = response.body.getReader()
      const decoder = new TextDecoder()

      while (true) {
        const { done, value } = await reader.read()
        if (done) {
          break
        }

        const chunk = decoder.decode(value, { stream: true })
        setMessages((prev) =>
          prev.map((item) =>
            item.id === aiId
              ? { ...item, content: `${item.content}${chunk}` }
              : item,
          ),
        )
      }
    } catch (error) {
      setMessages((prev) =>
        prev.map((item) =>
          item.id === aiId
            ? {
                ...item,
                content:
                  error.message ||
                  'Failed to reach the AI assistant. Please try again.',
              }
            : item,
        ),
      )
    } finally {
      setIsSending(false)
    }
  }

  const onSubmit = async (event) => {
    event.preventDefault()
    await sendMessage()
  }

  const handleQuickAction = async (text) => {
    setInput(text)
    await sendMessage(text)
  }

  const clearChat = () => {
    setMessages([createWelcomeMessage(modelStatus)])
  }

  const copyLastAssistant = async () => {
    const latestAssistant = [...messages].reverse().find((item) => item.role === 'assistant' && item.id !== 'welcome')
    if (!latestAssistant?.content) {
      return
    }

    try {
      await navigator.clipboard.writeText(latestAssistant.content)
    } catch {
      // ignore clipboard errors
    }
  }

  const exportConversationJson = () => {
    const exportable = messages
      .filter((item) => item.id !== 'welcome')
      .map((item) => ({
        role: item.role,
        content: item.content,
        createdAt: item.createdAt ?? Date.now(),
      }))

    const filename = `chat-${new Date().toISOString().replace(/[:.]/g, '-')}.json`
    downloadFile(JSON.stringify(exportable, null, 2), filename, 'application/json')
  }

  const exportConversationCsv = () => {
    const header = ['role', 'createdAt', 'content']
    const rows = messages
      .filter((item) => item.id !== 'welcome')
      .map((item) => [
        item.role,
        new Date(item.createdAt ?? Date.now()).toISOString(),
        item.content,
      ])

    const csv = [header, ...rows]
      .map((row) => row.map(toCsvValue).join(','))
      .join('\n')

    const filename = `chat-${new Date().toISOString().replace(/[:.]/g, '-')}.csv`
    downloadFile(csv, filename, 'text/csv;charset=utf-8;')
  }

  return (
    <section className="ai-chat-shell">
      <header className="ai-header">
        <div className="ai-title-wrap">
          <span className="ai-title">TradeMind AI</span>
          <span className="model-badge mono">
            Groq {modelStatus?.model || 'llama-3.3-70b'}
          </span>
          <span className={`status-dot ${modelStatus?.status === 'ready' ? 'ready' : 'offline'}`}>
            {modelStatus?.status === 'ready' ? 'Online' : 'Offline'}
          </span>
        </div>
        <div className="ai-header-actions">
          <button type="button" className="ghost-btn" onClick={copyLastAssistant}>
            <Copy size={13} />
            Copy answer
          </button>
          <button type="button" className="ghost-btn" onClick={exportConversationCsv}>
            <Download size={13} />
            CSV
          </button>
          <button type="button" className="ghost-btn" onClick={exportConversationJson}>
            <Download size={13} />
            JSON
          </button>
          <button type="button" className="ghost-btn" onClick={clearChat}>
            <Trash2 size={13} />
            Clear
          </button>
        </div>
      </header>

      <div className="ai-messages" role="log" aria-live="polite">
        {messages.map((message) => (
          <article
            key={message.id}
            className={`message-row ${message.role === 'user' ? 'user' : 'assistant'}`}
          >
            {message.role === 'assistant' ? (
              <span className="assistant-icon">
                <Bot size={14} />
              </span>
            ) : null}
            <div className={`message-bubble ${message.role}`}>
              {message.role === 'assistant' ? (
                <ReactMarkdown>{message.content || '...'}</ReactMarkdown>
              ) : (
                <p>{message.content}</p>
              )}
            </div>
          </article>
        ))}
        <div ref={messagesEndRef} />
      </div>

      <form className="ai-input-wrap" onSubmit={onSubmit}>
        <div className="input-row">
          <input
            type="text"
            value={input}
            onChange={(event) => setInput(event.target.value)}
            placeholder="Ask about risk, positions, or recent activity..."
            disabled={isSending}
          />
          <button type="submit" disabled={!canSend}>
            <SendHorizontal size={14} />
            Send
          </button>
        </div>

        <div className="quick-actions">
          {quickActions.map((action) => (
            <button
              key={action}
              type="button"
              className="quick-action-btn"
              onClick={() => handleQuickAction(action)}
              disabled={isSending}
            >
              <Sparkles size={12} />
              {action}
            </button>
          ))}
          <button
            type="button"
            className="quick-action-btn"
            onClick={() => handleQuickAction('Re-evaluate risk with the latest account changes.')}
            disabled={isSending}
          >
            <RefreshCcw size={12} />
            Refresh risk view
          </button>
        </div>
      </form>
    </section>
  )
}

export default AIChat
