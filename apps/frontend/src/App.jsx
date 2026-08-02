import { useState } from 'react'

export default function App() {
  const [url, setUrl] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setError(null)
    setResult(null)
    setLoading(true)
    try {
      const res = await fetch('/api/shorten', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url }),
      })
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(
          body.detail ? JSON.stringify(body.detail) : `HTTP ${res.status}`,
        )
      }
      setResult(await res.json())
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <main style={styles.page}>
      <div style={styles.card}>
        <h1 style={styles.title}>🔗 ShortLink</h1>
        <p style={styles.sub}>Dán một URL dài, nhận link ngắn.</p>

        <form onSubmit={submit} style={styles.form}>
          <input
            style={styles.input}
            type="url"
            required
            placeholder="https://example.com/very/long/url"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
          />
          <button style={styles.button} type="submit" disabled={loading}>
            {loading ? 'Đang tạo…' : 'Shorten'}
          </button>
        </form>

        {result && (
          <div style={styles.result}>
            <span>Link ngắn của bạn:</span>
            <a href={result.short_url} target="_blank" rel="noreferrer">
              {result.short_url}
            </a>
          </div>
        )}
        {error && <div style={styles.error}>Lỗi: {error}</div>}
      </div>
    </main>
  )
}

const styles = {
  page: {
    minHeight: '100vh',
    display: 'grid',
    placeItems: 'center',
    fontFamily: 'system-ui, sans-serif',
    background: '#0f172a',
  },
  card: {
    background: '#fff',
    padding: '2rem',
    borderRadius: '16px',
    width: 'min(90vw, 460px)',
    boxShadow: '0 10px 40px rgba(0,0,0,.3)',
  },
  title: { margin: 0, fontSize: '1.8rem' },
  sub: { color: '#64748b', marginTop: '.25rem' },
  form: { display: 'flex', gap: '.5rem', marginTop: '1.25rem' },
  input: {
    flex: 1,
    padding: '.6rem .75rem',
    borderRadius: '8px',
    border: '1px solid #cbd5e1',
    fontSize: '1rem',
  },
  button: {
    padding: '.6rem 1rem',
    borderRadius: '8px',
    border: 'none',
    background: '#2563eb',
    color: '#fff',
    fontWeight: 600,
    cursor: 'pointer',
  },
  result: {
    marginTop: '1.25rem',
    display: 'flex',
    flexDirection: 'column',
    gap: '.25rem',
    wordBreak: 'break-all',
  },
  error: { marginTop: '1rem', color: '#dc2626' },
}
