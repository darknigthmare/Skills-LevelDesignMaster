/**
 * Échantillonner une zone de test figée. canStand(x, y) vérifie le gabarit
 * du personnage dans le moteur. En 3D, y désigne le second axe au sol.
 * Aucun accès réseau, disque, DOM ni modification de la scène.
 */
export function sampleGround({name, unit, origin, step, width, height, speed,
                              moves, starts, groups, canStand}) {
  if (!Number.isSafeInteger(width) || !Number.isSafeInteger(height) ||
      width < 1 || height < 1 || width * height > 200000) {
    throw new RangeError("Choisir de 1 à 200 000 positions par secteur");
  }
  if (!Array.isArray(origin) || origin.length !== 2 ||
      !origin.every(Number.isFinite) || !(Number.isFinite(step) && step > 0) ||
      !(Number.isFinite(speed) && speed > 0) || ![4, 8].includes(moves) ||
      typeof canStand !== "function") {
    throw new TypeError("Origine, pas, mouvement ou test de collision invalide");
  }
  const rows = [];
  for (let j = 0; j < height; j++) {
    let line = "";
    for (let i = 0; i < width; i++) {
      const x = origin[0] + i * step;
      const y = origin[1] + j * step;
      if (!Number.isFinite(x) || !Number.isFinite(y)) throw new RangeError("Coordonnée hors limites");
      const free = canStand(x, y);
      if (typeof free !== "boolean") {
        throw new TypeError("canStand doit renvoyer un booléen synchrone");
      }
      line += free ? "." : "#";
    }
    rows.push(line);
  }
  return JSON.stringify({name, unit, origin, step, speed, moves, rows, starts, groups}, (key, value) => {
    if (typeof value === "number" && !Number.isFinite(value)) throw new RangeError("Nombre non fini");
    return value;
  }, 2);
}
