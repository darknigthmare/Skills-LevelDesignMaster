/** Lecture seule. Fournir les métadonnées du moteur et un adaptateur vers les positions monde. */
export function capture(plan, meta, instances, read) {
  const {scene, phase, build, source, unit} = meta;
  if (![scene, phase, unit, build].every(s => typeof s === 'string' && s.trim()) ||
      !['game', 'synthetic'].includes(source)) throw new TypeError('Provenance incomplète');
  const entities = [];
  for (const instance of instances) {
    const {id, role, active, placeholder, at} = read(instance);
    if (![id, role].every(s => typeof s === 'string' && s.trim()) ||
        typeof active !== 'boolean' || typeof placeholder !== 'boolean' ||
        !Array.isArray(at) || at.length !== plan.dimensions ||
        !Array.from(at).every(v => Number.isFinite(v) && Math.abs(v) <= 1e10))
      throw new TypeError('Entité, position ou état manquant');
    if (entities.length >= 50000) throw new RangeError('Découper la scène par secteur');
    entities.push({id, role, active, placeholder, at: [...at]});
  }
  return {...plan, capture: {scene, phase, build, source, unit, entities}};
}
