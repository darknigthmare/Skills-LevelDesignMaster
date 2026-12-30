/** Horloge de test hors ligne. Aucun écouteur global ni envoi de données. */
export function beginAttempt({id, profile, source, zone, mode = 'main'}, clock = () => performance.now()) {
  const valid = value => typeof value === 'string' && value.trim().length > 0
  const modes = ['main', 'optional', 'replay', 'wait', 'load', 'pause', 'cinematic']
  if (!valid(id) || !valid(zone) || !modes.includes(mode) ||
      !['direct','exploration','discovery'].includes(profile) || !['author','new_player','bot'].includes(source))
    throw new TypeError('Partie invalide')
  const spans = []
  const start = clock()
  let previous = start, until = 0, ended = false
  if (!Number.isFinite(start)) throw new TypeError('Horloge invalide')
  function close(action) {
    if (ended) throw new Error('Partie terminée')
    const now = clock()
    const until_ms = Math.round(now - start)
    if (!Number.isFinite(now) || now < previous || until_ms > 1e9) throw new RangeError('Horloge invalide')
    if (until_ms > until || action) {
      if (spans.length >= 50000) throw new RangeError('Découper la session')
      spans.push({mode, zone, until_ms, ...(action && {action})})
    }
    previous = now
    until = until_ms
  }
  return {
    change(nextMode, nextZone = zone) {
      if (!valid(nextZone) || !modes.includes(nextMode)) throw new TypeError('Phase inconnue')
      close()
      mode = nextMode
      zone = nextZone
    },
    accept(verb, target, effect) {
      if (modes.indexOf(mode) >= 3 || ![verb, target, effect].every(valid)) throw new TypeError('Action invalide')
      close({verb, target, effect})
    },
    finish(outcome) {
      if (!['completed','abandoned'].includes(outcome)) throw new TypeError('Issue inconnue')
      close()
      if (until === 0) throw new RangeError('Aucune durée mesurée')
      ended = true
      return {id, source, profile, outcome, spans}
    }
  }
}
