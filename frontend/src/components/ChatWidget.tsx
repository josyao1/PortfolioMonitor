import { useRef, useState } from 'react'
import type { PointerEvent as ReactPointerEvent } from 'react'

// The corner "pilot light" for the Numbers panel's chat. Wiring this
// input up to the real Claude/MCP chat loop is a later build step (2/4);
// for now this is the interactive shell — open, close, resize — with a
// placeholder exchange standing in for a live conversation.
export function ChatWidget() {
  const [open, setOpen] = useState(false)
  const panelRef = useRef<HTMLDivElement>(null)
  const fabRef = useRef<HTMLButtonElement>(null)
  const closeRef = useRef<HTMLButtonElement>(null)
  const resizing = useRef<{ x: number; y: number; w: number; h: number } | null>(null)

  function openChat() {
    setOpen(true)
    requestAnimationFrame(() => closeRef.current?.focus())
  }

  function closeChat() {
    setOpen(false)
    fabRef.current?.focus()
  }

  function onHandlePointerDown(e: ReactPointerEvent<HTMLDivElement>) {
    const rect = panelRef.current?.getBoundingClientRect()
    if (!rect) return
    resizing.current = { x: e.clientX, y: e.clientY, w: rect.width, h: rect.height }
    e.currentTarget.setPointerCapture(e.pointerId)
  }

  function onHandlePointerMove(e: ReactPointerEvent<HTMLDivElement>) {
    const start = resizing.current
    if (!start || !panelRef.current) return
    const dx = start.x - e.clientX
    const dy = start.y - e.clientY
    const maxW = Math.min(640, window.innerWidth - 48)
    const maxH = Math.min(720, window.innerHeight - 48)
    const newW = Math.min(maxW, Math.max(300, start.w + dx))
    const newH = Math.min(maxH, Math.max(360, start.h + dy))
    panelRef.current.style.setProperty('--chat-w', `${newW}px`)
    panelRef.current.style.setProperty('--chat-h', `${newH}px`)
  }

  function onHandlePointerUp() {
    resizing.current = null
  }

  return (
    <>
      <button
        ref={fabRef}
        type="button"
        className={`chat-fab${open ? ' is-hidden' : ''}`}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls="chatPanel"
        aria-label="Open Numbers chat"
        onClick={openChat}
      >
        <span className="fab-dot" aria-hidden="true" />
      </button>

      <div
        id="chatPanel"
        ref={panelRef}
        className={`chat-panel${open ? ' open' : ''}`}
        role="dialog"
        aria-modal="false"
        aria-label="Numbers chat"
        inert={!open}
        onKeyDown={(e) => {
          if (e.key === 'Escape') closeChat()
        }}
      >
        <div
          className="chat-resize-handle"
          aria-hidden="true"
          onPointerDown={onHandlePointerDown}
          onPointerMove={onHandlePointerMove}
          onPointerUp={onHandlePointerUp}
          onPointerCancel={onHandlePointerUp}
        />
        <div className="chat-header">
          <span className="title">Numbers · Chat</span>
          <button
            ref={closeRef}
            type="button"
            className="chat-close"
            aria-label="Close chat"
            onClick={closeChat}
          >
            ×
          </button>
        </div>
        <div className="chat-body">
          <div className="msg user">
            <span className="who">You</span>
            How am I tracking against target right now?
          </div>
          <div className="msg assistant">
            <span className="who">Numbers</span>
            All three asset classes are within <strong>0.6 points</strong> of target. US
            equity is <strong>0.53 under</strong>, intl equity and cash are each a touch
            over. Nothing crosses a threshold worth trading on.
          </div>
        </div>
        <div className="chat-input-row">
          <input
            className="chat-input"
            type="text"
            placeholder="Ask about holdings, drift, or contribution room…"
          />
        </div>
      </div>
    </>
  )
}
