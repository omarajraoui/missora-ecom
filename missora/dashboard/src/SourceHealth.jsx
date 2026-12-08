import { sourceHealthRows } from './sourceHealth'

function successDate(value) {
  const date = value ? new Date(value) : null
  return date && Number.isFinite(date.getTime())
    ? date.toLocaleString('fr-FR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
    : 'Non connue'
}

export default function SourceHealth({ statuses, offers, scanDate }) {
  const rows = sourceHealthRows(statuses, offers, scanDate)
  if (!rows.length) return null
  // Folded by default: on a phone the list would push the offers a screen down. The summary says what matters.
  const count = tone => rows.filter(row => row.tone === tone).length
  const parts = [[count('ok'), 'OK'], [count('partial'), 'partielle' + (count('partial') > 1 ? 's' : '')], [count('error'), 'en erreur']]
    .filter(([n]) => n > 0).map(([n, label]) => `${n} ${label}`)
  return <details className="source-health">
    <summary>Santé des sources <span>{parts.join(' · ')}</span></summary>
    <ul>
      {rows.map(row => <li key={row.name}>
        <div className="source-health-heading"><strong>{row.name}</strong><span className={`source-health-status source-health-${row.tone}`}>{row.status}</span></div>
        <div>{row.fetched} offres lues{row.carriedOver > 0 && <span className="source-health-kept"> · {row.carriedOver} offres conservées</span>}</div>
        <div>Dernière réussite : <time>{successDate(row.lastSuccess)}</time></div>
      </li>)}
    </ul>
  </details>
}
