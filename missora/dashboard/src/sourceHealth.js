const SOURCES = { 'Free-Work': 'freework', FreelanceRepublik: 'freelancerepublik', Himalayas: 'himalayas',
  Remotive: 'remotive', 'France Travail': 'francetravail', 'Sites entreprises': 'company' }

export function sourceHealthRows(statuses = {}, offers = [], scanDate) {
  return Object.entries(statuses || {}).map(([name, report]) => ({
    name,
    status: report.status === 'ok' ? 'OK' : report.status === 'partial' ? 'Partielle' : report.status === 'error' ? 'En erreur' : 'À vérifier',
    tone: ['ok', 'partial', 'error'].includes(report.status) ? report.status : 'unknown',
    fetched: Number.isFinite(report.fetched) && report.fetched >= 0 ? report.fetched : 0,
    lastSuccess: report.last_success_at || report.last_success || (report.status === 'ok' ? scanDate : null),
    carriedOver: offers.filter(offer => offer.carried_over && offer.source === (SOURCES[name] || name)).length,
  }))
}
