/* Atelier du corpus, commun au navigateur hors ligne et à Node. */
"use strict";
const AtlasLab = (() => {
  const cases = new Map();
  function ensure(ok, message) {
    if (!ok) throw new Error(message);
  }
  function register(model) {
    ensure(!cases.has(model.id), "Mesure déjà enregistrée.");
    cases.set(model.id, model);
  }
  function sum(xs) { return xs.reduce((a,b) => a+b, 0); }

  register({
    id:'duree',title:'Durée utile et chemin le plus court',topic:'duree',
    games:['death-stranding','80-days'],
    intro:'Chronomètre des activités successives, sans chevauchement. Décris un seul embranchement avec des routes exclusives. Ajoute une route à zéro si le détour est facultatif. Pour un parcours linéaire, inscris simplement zéro dans les routes.',
    formula:'Durée directe = somme des activités communes + minimum des routes. Retirer les attentes avant de comparer à la cible active. Les extrêmes des routes donnent la plage utile, hors répétitions.',
    fields:[
      ['commun','Activités communes successives (s)','nums',0,[120,35,35,35],[120,35,35,35]],
      ['routes','Durée active de chaque route alternative (s)','nums',0,[0,45,95],[135,150,180]],
      ['attente','Attentes imposées sur le trajet direct (s)','num',0,30,30],
      ['cible','Cible de jeu actif sur le trajet direct (s)','num',0,360,360]
    ],
    calc(v){
      ensure(v.cible>0,'La cible doit être positive.');
      const base=sum(v.commun), mini=Math.min(...v.routes), rapide=base+mini, maxi=base+Math.max(...v.routes);
      const manque=Math.max(0,v.cible-rapide);
      return {metrics:[
        ['Jeu actif le plus court',rapide,'s'],['Jeu actif le plus long',maxi,'s'],
        ['Temps direct avec attente',rapide+v.attente,'s'],['Jeu actif manquant',manque,'s'],
        ['Écart entre les routes',maxi-rapide,'s'],['Jeu actif sur le trajet direct',100*rapide/(rapide+v.attente||1),'%']
      ],advice:manque>0?
        'Rejouer la route n° '+(v.routes.indexOf(mini)+1)+'. Identifier une décision absente ou contournée. Prototyper un choix de préparation dont la conséquence revient à l’extraction. Ne pas combler le temps par une attente ou une marche uniforme.':
        'Le parcours direct atteint la cible déclarée. Vérifier si chaque étape modifie une décision et si les retours maîtrisés peuvent être abrégés.'};
    }
  });

  register({
    id:'cadence',title:'Décisions trop rapprochées et temps creux',topic:'respiration',
    games:['left-4-dead','tetris-effect'],
    intro:'Noter le moment où chaque décision devient nécessaire, en incluant les signaux simultanés. Les bornes sont celles de la scène. Les seuils doivent venir de la tâche du joueur et du contrôleur.',
    formula:'Sur les écarts internes, compter les intervalles strictement sous le temps de lecture. Sur tous les intervalles, début et fin inclus, mesurer les silences au-delà de la durée choisie.',
    fields:[
      ['temps','Décisions, dans l’ordre (s)','nums',0,[6,8,9,13,39,42],[6,12,19,26,34,42]],
      ['fin','Fin du segment (s)','num',0,50,50],
      ['lecture','Temps nécessaire à une décision (s)','num',0,4,4],
      ['pause','Écart maximal à examiner (s)','num',0,12,12]
    ],
    calc(v){
      const t=v.temps;
      ensure(t.length>=2 && v.fin>0 && v.lecture>0 && v.pause>=v.lecture,'Utiliser au moins deux décisions et des seuils positifs dans l’ordre lecture puis pause.');
      ensure(t.every((x,i)=>x<=v.fin&&(!i||x>=t[i-1])),'Ordonner les décisions entre zéro et la fin du segment.');
      const gaps=t.slice(1).map((x,i)=>x-t[i]),all=[t[0],...gaps,v.fin-t[t.length-1]];
      const eps=Number.EPSILON*v.fin*4;
      const tight=g=>g+eps<v.lecture, quiet=g=>g>v.pause+eps;
      const first=gaps.findIndex(tight), long=all.findIndex(quiet);
      return {metrics:[
        ['Décisions par minute',60*t.length/v.fin,'/min'],['Paires trop serrées',gaps.filter(tight).length,'paires'],
        ['Écart interne minimal',Math.min(...gaps),'s'],['Plus long silence',Math.max(...all),'s'],
        ['Silences à examiner',all.filter(quiet).length,'plages']
      ],advice:(first>=0?'Séparer d’abord les décisions '+(first+1)+' et '+(first+2)+'. ':'')+
        (long>=0?'Examiner la plage qui commence à '+[0,...t][long]+' s. Préserver une contemplation ou un soin utile avant de redistribuer les signaux.':
        first>=0?'Annoncer le geste suivant plus tôt. Contrôler ensuite le temps de réaction.':'Tester la compréhension des signaux même si l’espacement prévu est respecté.')};
    }
  });

  register({
    id:'equipage',title:'Temps sans action de chaque équipier',topic:'equipe',
    games:['lovers-in-a-dangerous-spacetime','keep-talking-and-nobody-explodes'],
    intro:'Pour chaque rôle, relever les périodes où le joueur peut décider, préparer, observer utilement ou agir. Un rôle présent mais jamais sollicité compte aussi. Identifiants de 1 à l’effectif. Pour aucun intervalle, utiliser une durée nulle au temps zéro.',
    formula:'Fusionner les interventions qui se chevauchent pour chaque rôle. Mesurer les absences avant, entre et après ses actions. Le taux collectif divise la somme des temps actifs par durée × effectif.',
    fields:[
      ['taille','Rôles présents','int',1,3,3],
      ['fin','Durée commune (s)','num',0,80,80],
      ['roles','Numéro de rôle par intervalle','ints',1,[1,2,2,3],[1,2,2,3,3]],
      ['debut','Débuts des intervalles (s)','nums',0,[0,10,35,60],[0,10,35,15,60]],
      ['sortie','Fins correspondantes (s)','nums',0,[70,40,65,75],[70,40,65,45,75]],
      ['limite','Attente continue à ne pas dépasser (s)','num',0,25,25]
    ],
    calc(v){
      ensure(v.taille<=128 && v.fin>0,'Utiliser de 1 à 128 rôles et une durée positive.');
      ensure(v.roles.length===v.debut.length&&v.debut.length===v.sortie.length,'Aligner rôles, débuts et fins.');
      const tasks=Array.from({length:v.taille},()=>[]);
      v.roles.forEach((role,i)=>{
        const start=v.debut[i],end=v.sortie[i];
        ensure(role<=v.taille&&start<=end&&end<=v.fin&&(end>start||end===0),'Vérifier le rôle ou les bornes de la tâche '+(i+1)+'.');
        if(end>start)tasks[role-1].push([start,end]);
      });
      const totals=[],waits=[];
      for(const row of tasks){
        let last=0,active=0,gap=0;
        for(const [a,b] of row.sort((x,y)=>x[0]-y[0])){
          gap=Math.max(gap,a-last);active+=Math.max(0,b-Math.max(a,last));last=Math.max(last,b);
        }
        totals.push(active);waits.push(Math.max(gap,v.fin-last));
      }
      const top=Math.max(...waits), who=waits.indexOf(top)+1;
      return {metrics:[['Activité moyenne',100*sum(totals)/(v.taille*v.fin),'%'],['Plus longue attente',top,'s'],
        ['Rôles au-delà de la limite',waits.filter(g=>g>v.limite).length,'rôles'],
        ['Rôles sans tâche',totals.filter(g=>!g).length,'rôles'],['Écart de temps actif',Math.max(...totals)-Math.min(...totals),'s']],
        advice:top>v.limite?'Revoir le rôle '+who+'. Lui confier une observation ou une préparation qui change la prochaine décision d’un partenaire.':
        'Le temps sans tâche respecte la limite. Permuter les rôles et vérifier si chaque intervention change réellement la situation.'};
    }
  });

  register({
    id:'portee',title:'Accessibilité des commandes en VR',topic:'prise',
    games:['into-the-radius-vr','i-expect-you-to-die'],
    intro:'Mesurer les décalages de chaque prise depuis une origine stable associée au joueur. Utiliser une enveloppe de test calibrée sur la posture et la main choisies. Ce modèle sphérique ignore orientation, fatigue, occlusion et obstacles.',
    formula:'Distance en cm = √(x² + y² + z²). La marge soustrait la plus grande distance au rayon utilisable mesuré. Les prises sur la frontière sont incluses.',
    fields:[
      ['x','Écarts latéraux signés (cm)','nums',-10000,[10,20,-42],[10,20,-24]],
      ['y','Hauteurs relatives signées (cm)','nums',-10000,[0,18,24],[0,18,16]],
      ['z','Profondeurs relatives (cm)','nums',-10000,[28,36,38],[28,36,35]],
      ['rayon','Rayon utilisable mesuré (cm)','num',0,50,50]
    ],
    calc(v){
      ensure(v.rayon>0&&v.x.length===v.y.length&&v.x.length===v.z.length,'Aligner les trois axes et saisir un rayon positif.');
      const dist=v.x.map((x,i)=>Math.hypot(x,v.y[i],v.z[i]));
      const far=Math.max(...dist), missed=dist.filter(d=>d>v.rayon).length;
      return {metrics:[['Prises hors portée',missed,'prises'],['Distance maximale',far,'cm'],['Marge la plus faible',v.rayon-far,'cm'],
        ['Prises dans l’enveloppe',100*(1-missed/dist.length),'%']], advice:missed?
        'Rapprocher la prise '+(dist.indexOf(far)+1)+' ou proposer une commande équivalente. Tester de nouveau dans la posture choisie.':
        'Tester la trajectoire de la main en présence du décor et les conflits de saisie. Refaire les prises avec l’autre main et une posture différente.'};
    }
  });

  register({
    id: 'menaces',
    title: 'Chevauchement des attaques et temps de répit',
    topic: 'menaces',
    games: ['streets-of-rage-4', 'left-4-dead'],
    intro: 'Aligne les trois listes par attaque et répète le même identifiant pour un même ennemi. Ne relève que les intervalles où il peut toucher la cible. Les répits internes excluent l’attente avant et après le combat.',
    formula: 'Entre deux événements, compte les ennemis distincts actifs, début inclus et fin exclue. Cumule les secondes au-dessus du plafond et les pauses sans menace assez longues pour le geste choisi.',
    fields: [
      ['actors', 'Identifiants des assaillants par attaque', 'ints', 0, [1, 2, 1, 3, 4], [1, 2, 1, 3, 4]],
      ['starts', 'Débuts des attaques (s)', 'nums', 0, [0, 1, 1.5, 2, 6], [0, 1, 1.5, 5, 5.5]],
      ['ends', 'Fins des attaques (s)', 'nums', 0, [2, 3, 3, 5, 7], [2, 3, 3, 8, 6.5]],
      ['cap', 'Plafond simultané (assaillants)', 'int', 1, 2, 2],
      ['rest', 'Temps pour agir sans menace (s)', 'num', 0, 1.5, 1.5]
    ],
    calc(v) {
      const { actors, starts, ends, cap, rest } = v
      ensure(starts.length > 0 && starts.length === ends.length && actors.length === starts.length,
        'Fournis un identifiant, un début et une fin pour chaque attaque.')
      const events = []
      for (let i = 0; i < starts.length; i++) {
        ensure(ends[i] > starts[i], 'La fin de l’attaque ' + (i + 1) + ' doit suivre son début.')
        events.push([starts[i], actors[i], 1], [ends[i], actors[i], -1])
      }
      events.sort((a, b) => a[0] - b[0])
      const active = new Map()
      let peak = 0, peakAt = 0, over = 0, pauses = 0, useful = 0, longest = 0
      let last = events[0][0]
      for (const [time, actor, delta] of events) {
        const span = time - last
        if (span > 0) {
          if (active.size > peak) {
            peak = active.size
            peakAt = last
          }
          if (active.size > cap) over += span
          if (active.size === 0) {
            longest = Math.max(longest, span)
            if (span >= rest || rest - span <= Number.EPSILON * time) {
              pauses++
              useful += span
            }
          }
        }
        const count = (active.get(actor) || 0) + delta
        if (count === 0) active.delete(actor)
        else active.set(actor, count)
        last = time
      }
      const advice = over > 0
        ? 'Rejoue le premier pic depuis le centre et le bord. Décale un assaillant ou coupe sa ligne de vue, puis mesure la nouvelle durée de dépassement.'
        : 'Le plafond est respecté. Vérifie encore que les attaques qui coïncident laissent une direction de fuite lisible.'
      return {
        metrics: [
          ['Pic simultané', peak, 'assaillants'],
          ['Début du premier pic', peakAt, 's'],
          ['Au-dessus du plafond', over, 's'],
          ['Répits utiles', pauses, 'fenêtres'],
          ['Durée cumulée des répits utiles', useful, 's'],
          ['Plus long répit', longest, 's']
        ],
        advice: advice + (pauses
          ? ' Essaie le geste complet pendant ces répits en tenant compte des projectiles encore en vol.'
          : ' Aucun répit interne ne couvre le geste choisi. Si ce geste est nécessaire, retarde la vague suivante et teste la reprise.')
      }
    }
  })

  register({
    id: 'saut',
    title: 'Portée et marge de réception',
    topic: 'vitesse',
    games: ['celeste', 'super-mario-bros'],
    intro: 'Modèle 2D depuis le bord, pieds réduits à un point, vitesse horizontale fixe et gravité constante. La plateforme se traverse par-dessous. Mesure les paramètres sans assistance, accélération en vol ni obstacle.',
    formula: 'Sommet H = vy²/(2g). Pour une cible à h ≤ H, teste la descente à t = (vy + √(vy² − 2gh))/g en secondes. Sinon teste le sommet à vy/g. La marge horizontale de x = vx × t est la plus petite distance signée aux deux bords en mètres.',
    fields: [
      ['vy', 'Impulsion verticale, vitesse initiale (m/s)', 'num', 0, 8, 8],
      ['gravity', 'Gravité vers le bas (m/s²)', 'num', 0, 16, 16],
      ['height', 'Hauteur cible, positive vers le haut (m)', 'num', -Number.MAX_VALUE, 1.5, 1.5],
      ['vx', 'Vitesse horizontale (m/s)', 'num', 0, 6, 6],
      ['gap', 'Largeur du vide (m)', 'num', 0, 5, 4],
      ['width', 'Largeur utile de la plateforme (m)', 'num', 0, 2, 2]
    ],
    calc(v) {
      const { vy, gravity, height, vx, gap, width } = v
      ensure(gravity > 0 && vy > 0 && width > 0, 'Gravité, impulsion et largeur de réception doivent être strictement positives.')
      const apex = vy * vy / (2 * gravity)
      const clearance = apex - height
      const high = clearance < 0
      const time = high ? vy / gravity : (vy + Math.sqrt(2 * gravity * clearance)) / gravity
      const x = vx * time
      const far = gap + width
      const margin = Math.min(x - gap, far - x)
      ensure([apex, clearance, time, x, far, margin].every(Number.isFinite), 'Ces paramètres dépassent la précision du modèle de saut.')
      const possible = !high && margin >= 0
      let advice
      if (high) {
        advice = 'La plateforme dépasse le sommet. Les valeurs horizontales sont mesurées au sommet et ne décrivent aucune réception. Abaisse la cible ou ajoute un appui intermédiaire avant de retoucher le vide.'
      } else if (x < gap) {
        advice = 'Les pieds redescendent avant le premier bord. Rapproche ce bord ou offre de quoi prendre davantage de vitesse, puis mesure le saut avec un départ légèrement anticipé.'
      } else if (x > far) {
        advice = 'Le saut dépasse la plateforme. Allonge le bord éloigné ou rends le ralentissement possible avant l’impulsion, puis teste la réception à pleine vitesse.'
      } else if (margin === 0 || clearance === 0) {
        advice = 'La trajectoire touche exactement une limite. Rejoue avec le pas physique réel et décale l’impulsion d’une image dans chaque sens avant de valider.'
      } else {
        advice = 'La trajectoire tombe dans la zone utile. Compare la marge au déplacement réel des pieds entre deux images et reteste avec les collisions du personnage.'
      }
      return {
        metrics: [
          ['Hauteur maximale', apex, 'm'],
          ['Marge verticale', clearance, 'm'],
          ['Temps jusqu’au point testé', time, 's'],
          ['Distance horizontale au point testé', x, 'm'],
          ['Marge horizontale au point testé', margin, 'm'],
          ['Réception possible', Number(possible), '0 ou 1']
        ],
        advice
      }
    }
  })

  register({
    id: 'freinage',
    title: 'Visibilité et freinage avant un virage',
    topic: 'vitesse',
    games: ['gran-turismo-7', 'trackmania'],
    intro: 'Mesure le long de la trajectoire depuis le premier indice lisible jusqu’à l’entrée du virage. Le véhicule garde sa vitesse pendant la réaction puis freine à décélération constante jusqu’à la cible. Utilise les mesures du jeu sur ce revêtement.',
    formula: 'Convertis les km/h en m/s en divisant par 3,6. Si v dépasse la cible u, il faut v × réaction + (v² − u²)/(2a) mètres. La marge soustrait cette distance à la visibilité. À la vitesse cible, aucun freinage n’est nécessaire.',
    fields: [
      ['sight', 'Distance visible avant le virage (m)', 'num', 0, 68, 96],
      ['speed', 'Vitesse d’approche (km/h)', 'num', 0, 108, 108],
      ['target', 'Vitesse visée à l’entrée (km/h)', 'num', 0, 54, 54],
      ['reaction', 'Lecture et réaction (s)', 'num', 0, 0.8, 0.8],
      ['decel', 'Décélération effective (m/s²)', 'num', 0, 6, 6]
    ],
    calc(v) {
      const { sight, speed, target, reaction, decel } = v
      ensure(speed > 0 && decel > 0, 'La vitesse d’approche et la décélération doivent être strictement positives.')
      ensure(target <= speed, 'Pour un freinage, la vitesse visée ne peut pas dépasser la vitesse d’approche.')
      const before = speed / 3.6
      const after = target / 3.6
      const reactionDistance = target < speed ? before * reaction : 0
      const brakingDistance = (before - after) * (before + after) / (2 * decel)
      const required = reactionDistance + brakingDistance
      const margin = sight - required
      const entry = margin >= 0 ? target : sight <= reactionDistance ? speed
        : 3.6 * Math.sqrt(Math.max(after * after, before * before - 2 * decel * (sight - reactionDistance)))
      ensure([reactionDistance, brakingDistance, required, entry, margin].every(Number.isFinite), 'Ces valeurs dépassent la précision du calcul de freinage.')
      let advice
      if (target === speed) {
        advice = 'Le véhicule aborde déjà le virage à la vitesse visée. Mesure une approche plus rapide pour éprouver le repère de freinage.'
      } else if (sight <= reactionDistance) {
        advice = 'Le virage commence avant tout freinage utile. Rends sa direction visible dès la ligne droite précédente et vérifie le repère avec la caméra la plus basse.'
      } else if (margin < 0) {
        advice = 'La vitesse reste excessive à l’entrée. Avance le premier indice lisible de la distance manquante ou ralentis l’approche, puis mesure à nouveau sur la ligne rapide.'
      } else if (margin === 0) {
        advice = 'Le freinage utilise toute la visibilité. Rejoue avec un délai de commande plus long ou une adhérence réduite pour repérer les sorties de piste.'
      } else {
        advice = 'La visibilité suffit dans ce scénario. Masque temporairement le premier repère par un concurrent pour tester la valeur du deuxième indice.'
      }
      return {
        metrics: [
          ['Distance de réaction requise', reactionDistance, 'm'],
          ['Distance de freinage requise', brakingDistance, 'm'],
          ['Visibilité nécessaire', required, 'm'],
          ['Marge de visibilité', margin, 'm'],
          ['Vitesse à l’entrée', entry, 'km/h']
        ],
        advice
      }
    }
  })

  register({
    id: 'rythme',
    title: 'Fenêtre de réussite et latence des commandes',
    topic: 'geste',
    games: ['hi-fi-rush', 'metal-hellsinger'],
    intro: 'Entre les écarts signés de chaque geste par rapport au signal, négatifs en avance, positifs en retard. Si les écarts mesurés incluent déjà la latence, saisis zéro pour celle-ci. Une correction positive décale la fenêtre vers plus tard.',
    formula: 'En millisecondes, compare écart + latence puis écart + latence − correction à l’intervalle fermé de −avance à +retard. Pour chaque série, réussite = 100 × gestes dans la fenêtre / gestes mesurés.',
    fields: [
      ['errors', 'Écarts signés des gestes (ms)', 'nums', -Number.MAX_VALUE, [-42, -18, -6, 4, 17, 26, 53], [-42, -18, -6, 4, 17, 26, 53]],
      ['latency', 'Latence supplémentaire (ms)', 'num', 0, 35, 35],
      ['offset', 'Correction signée (ms)', 'num', -Number.MAX_VALUE, 0, 35],
      ['early', 'Avance tolérée (ms)', 'num', 0, 30, 30],
      ['late', 'Retard toléré (ms)', 'num', 0, 40, 40]
    ],
    calc(v) {
      const { errors, latency, offset, early, late } = v
      const count = errors.length
      ensure(count > 0, 'Relève au moins un écart de commande.')
      let hits = 0, tooEarly = 0, tooLate = 0, before = 0, after = 0
      for (const error of errors) {
        const raw = error + latency
        const corrected = raw - offset
        ensure(Number.isFinite(raw) && Number.isFinite(corrected), 'Écart ou correction hors des limites du calcul.')
        if (raw >= -early && raw <= late) hits++
        if (corrected < -early) tooEarly++
        if (corrected > late) tooLate++
        before += raw / count
        after += corrected / count
      }
      ensure(Number.isFinite(before) && Number.isFinite(after), 'Les moyennes dépassent les limites du calcul.')
      const adjusted = count - tooEarly - tooLate
      let advice
      if (adjusted < hits) {
        advice = 'La correction fait perdre des réussites. Reviens au réglage initial et vérifie le signe du décalage ainsi que la présence éventuelle de latence dans les relevés.'
      } else if (adjusted === count) {
        advice = 'Tous les gestes de cet échantillon passent après correction. Rejoue sur une autre sortie audio et avec une autre personne avant de conserver ce réglage.'
      } else if (tooEarly && tooLate) {
        advice = 'Des échecs subsistent des deux côtés. Isole les gestes après un changement de cadence et teste un signal plus clair avant de déplacer encore toute la fenêtre.'
      } else if (tooLate) {
        advice = 'Les échecs restants sont tardifs. Essaie une correction plus positive sur les mêmes gestes, puis vérifie que les entrées précoces restent valides.'
      } else {
        advice = 'Les échecs restants sont précoces. Réduis la correction signée ou teste une valeur négative, puis vérifie les entrées tardives.'
      }
      return {
        metrics: [
          ['Réussite avant correction', 100 * hits / count, '%'],
          ['Réussite après correction', 100 * adjusted / count, '%'],
          ['Écart moyen avant correction', before, 'ms'],
          ['Écart moyen après correction', after, 'ms'],
          ['Trop tôt après correction', tooEarly, 'gestes'],
          ['Trop tard après correction', tooLate, 'gestes']
        ],
        advice
      }
    }
  })

  register({
    id:'stocks', title:'Réserves au poste de travail', topic:'decor',
    games:['overcooked','two-point-hospital'],
    intro:'Chaque poste consomme au même rythme et garde ses propres caisses jusqu’au prochain ravitaillement. Compter uniquement les places accessibles sans bloquer la circulation.',
    formula:'Par poste, diviser la consommation en unités/min par 60, multiplier par le délai en secondes et par (1 + marge / 100). Diviser par la capacité et arrondir les caisses au supérieur par poste. Additionner les déficits locaux.',
    fields:[
      ['postes','Postes actifs','int',1,3,3],
      ['cadence','Unités consommées par poste et par minute','int',0,12,12],
      ['delai','Délai entre livraisons (s)','int',1,75,75],
      ['capacite','Capacité d’une caisse (unités)','int',1,10,10],
      ['marge','Réserve de sécurité (%)','int',0,20,20],
      ['places','Places accessibles par poste, dans l’ordre','ints',0,[1,3,2],[2,2,2]]
    ],
    calc(v){
      ensure(v.places.length === v.postes, 'Renseigner un nombre de places pour chaque poste, y compris zéro.');
      const besoin = v.cadence * v.delai * (100 + v.marge);
      const caisses = Math.ceil(besoin / (6000 * v.capacite));
      const total = caisses * v.postes;
      const places = v.places.reduce((a,b) => a+b, 0);
      const manques = v.places.map(n => Math.max(0, caisses-n));
      const deficit = manques.reduce((a,b) => a+b, 0);
      const premier = manques.findIndex(n => n > 0);
      ensure(Number.isSafeInteger(total) && Number.isSafeInteger(places), 'Réduire les quantités pour conserver un décompte exact des caisses et des places.');
      let advice;
      if (!caisses) {
        advice = 'Aucun consommable ne justifie de caisse. Retirer les réserves inutiles puis vérifier si le poste reste identifiable depuis le trajet principal.';
      } else if (deficit) {
        advice = 'Commencer par le poste ' + (premier+1) + '. ' + (places >= total
          ? 'Le nombre total de places suffit. Redistribuer les emplacements excédentaires vers les postes mal desservis.'
          : 'Il manque aussi de la place à l’échelle de la salle. Essayer une tournée plus fréquente ou une caisse de plus grande capacité.') +
          ' Rejouer une livraison avec tous les postes occupés et vérifier que le passage reste libre.';
      } else {
        advice = 'Chaque poste peut loger sa réserve. Placer les caisses du côté de la prise en main, laisser les places excédentaires libres et observer une tournée sous charge.';
      }
      return {metrics:[
        ['Besoin avec marge',besoin / 6000,'unités/poste'],
        ['Caisses par poste',caisses,'caisses'],
        ['Caisses requises',total,'caisses'],
        ['Places disponibles',places,'places'],
        ['Caisses sans place locale',deficit,'caisses'],
        ['Postes mal desservis',manques.filter(n => n > 0).length,'postes']
      ],advice};
    }
  });

  register({
    id:'atelier', title:'Du producteur au consommateur', topic:'economie',
    games:['factorio','satisfactory'],
    intro:'Suivre un seul produit en flux continu, avec stocks initiaux nuls, files sans limite et transport instantané à débit plafonné. La production continue même si une file se forme.',
    formula:'Le débit arrivé vaut le minimum entre production et transport, le débit servi le minimum entre arrivée et demande, en unités/min. Multiplier chaque écart de débit par la durée pour obtenir les stocks et le manque en unités.',
    fields:[
      ['production','Production (unités/min)','num',0,18,18],
      ['transport','Capacité de transport (unités/min)','num',0,10,16],
      ['demande','Consommation demandée (unités/min)','num',0,15,15],
      ['duree','Durée observée (min)','num',0,10,10]
    ],
    calc(v){
      ensure(v.duree > 0, 'Observer la chaîne pendant une durée strictement positive.');
      const arrivee = Math.min(v.production, v.transport);
      const servi = Math.min(arrivee, v.demande);
      const depart = (v.production-arrivee) * v.duree;
      const destination = (arrivee-servi) * v.duree;
      const manque = (v.demande-servi) * v.duree;
      ensure([depart,destination,manque,servi*v.duree].every(Number.isFinite), 'Réduire les débits ou la durée pour obtenir des volumes calculables.');
      let advice;
      if (!v.demande) {
        advice = 'Aucun débouché actif. Vérifier quand le chantier s’ouvre et où la production attendra avant la première commande.';
      } else if (servi < v.demande) {
        if (v.production < v.transport) {
          advice = 'La production limite les livraisons. Tester un second poste en amont et surveiller le moment où le transport sature.';
        } else if (v.transport < v.production) {
          advice = 'Le transport limite les livraisons. Essayer un passage parallèle entre les ateliers et mesurer la file au départ pendant la même durée.';
        } else {
          advice = 'Production et transport plafonnent ensemble. Améliorer un seul maillon laissera le débit servi inchangé. Comparer ensuite avec une variante qui augmente les deux.';
        }
      } else if (destination > 0) {
        advice = 'La consommation limite le flux utile. Tester une cadence amont plus faible et vérifier si le même chantier finit à temps sans encombrer sa zone de réception.';
      } else if (depart > 0) {
        advice = 'La demande est couverte mais le surplus reste au départ. Tester une pause du producteur avant d’élargir le passage vers un atelier déjà alimenté.';
      } else {
        advice = 'Le flux couvre exactement la demande. Retarder un convoi en jeu et mesurer le temps de reprise avant de choisir où placer un stock tampon.';
      }
      return {metrics:[
        ['Débit arrivé',arrivee,'unités/min'],
        ['Débit servi',servi,'unités/min'],
        ['Volume consommé',servi*v.duree,'unités'],
        ['Manque cumulé',manque,'unités'],
        ['Stock au départ',depart,'unités'],
        ['Stock à destination',destination,'unités']
      ],advice};
    }
  });

  register({
    id:'cartes', title:'Choix réels au fil des tours', topic:'choix',
    games:['hearthstone','marvel-snap'],
    intro:'Relever une décision par tour. Regrouper les actions qui produisent le même état pertinent, ressources et effets différés compris. Compter la passe si elle est permise. Ce regroupement dépend de votre analyse.',
    formula:'Un tour à zéro issue est bloqué, un tour à une seule issue est forcé. Diviser les tours forcés par tous les tours observés puis multiplier par 100. Toute autre valeur interrompt la série forcée.',
    fields:[
      ['legaux','Choix légaux à chaque tour','ints',0,[3,2,1,3,4,2],[3,2,1,3,4,2]],
      ['distincts','Issues distinctes aux mêmes tours','ints',0,[2,1,1,1,3,2],[2,2,1,2,3,2]]
    ],
    calc(v){
      const tours = v.legaux.length;
      ensure(tours > 0 && tours === v.distincts.length, 'Saisir deux séries non vides correspondant aux mêmes tours.');
      let bloques = 0, forces = 0, apparents = 0, suite = 0, record = 0, debut = 0;
      v.distincts.forEach((issues,i) => {
        const choix = v.legaux[i];
        ensure(issues <= choix, 'Au tour ' + (i+1) + ', le nombre d’issues dépasse celui des choix légaux.');
        ensure(!choix || issues > 0, 'Au tour ' + (i+1) + ', une action légale doit produire au moins une issue.');
        if (!issues) bloques++;
        if (issues === 1) {
          forces++;
          if (choix > 1) apparents++;
          suite++;
          if (suite > record) {
            record = suite;
            debut = i+2-suite;
          }
        } else {
          suite = 0;
        }
      });
      let advice;
      if (bloques) {
        advice = 'Vérifier le tour ' + (v.distincts.indexOf(0)+1) + ' avant d’évaluer la diversité. Distinguer une fin de manche voulue d’un blocage et tester une passe ou une défausse si le tour doit continuer.';
      } else if (record) {
        advice = 'La plus longue série forcée commence au tour ' + debut + '. ' + (apparents
          ? 'Au tour ' + (v.distincts.findIndex((n,i) => n === 1 && v.legaux[i] > 1)+1) + ', plusieurs actions se confondent. Modifier le coût futur de l’une puis rejouer avec le même tirage.'
          : 'Essayer une autre action légale en modifiant le coût d’une carte, puis vérifier si elle mène réellement à une autre position.');
      } else {
        advice = 'Chaque tour conserve plusieurs issues. Rejouer le même tirage en changeant une décision et vérifier si les deux stratégies restent défendables à la manche suivante.';
      }
      return {metrics:[
        ['Tours observés',tours,'tours'],
        ['Tours bloqués',bloques,'tours'],
        ['Tours forcés',forces,'tours'],
        ['Part de tours forcés',100*forces/tours,'%'],
        ['Plus longue série forcée',record,'tours'],
        ['Plusieurs choix, une issue',apparents,'tours']
      ],advice};
    }
  });

  register({
    id:'graines', title:'Trajets selon la graine', topic:'variation',
    games:['spelunky','deep-rock-galactic'],
    intro:'Mesurer le même trajet avec les mêmes capacités sur plusieurs graines, dans un ordre stable. Saisir 0 en cas d’échec. Sans réussite, les trois distances affichent 0 par convention. La longueur seule ne mesure ni le plaisir ni la durée.',
    formula:'Trier les distances positives en mètres pour obtenir extrêmes et médiane, en moyennant les deux valeurs centrales si nécessaire. Diviser les trajets atteignant le minimum local par toutes les graines, échecs compris, puis multiplier par 100.',
    fields:[
      ['trajets','Distances par graine (m, 0 si échec)','nums',0,[0,80,120,150,210],[95,110,120,150,175]],
      ['cible','Longueur minimale souhaitée (m)','num',0,100,100]
    ],
    calc(v){
      ensure(v.trajets.length >= 2, 'Comparer au moins deux graines avec le même protocole.');
      ensure(v.cible > 0, 'Choisir une longueur minimale strictement positive.');
      const valides = v.trajets.filter(n => n > 0).sort((a,b) => a-b);
      const n = valides.length, milieu = Math.floor(n/2);
      const mediane = !n ? 0 : n%2 ? valides[milieu]
        : valides[milieu-1] + (valides[milieu]-valides[milieu-1])/2;
      const echecs = v.trajets.length - n;
      const courts = valides.filter(n => n < v.cible).length;
      let advice;
      if (!n) {
        advice = 'Aucun trajet abouti. Les zéros signalent des mesures absentes. Rejouer la première graine, vérifier départ, sortie et franchissements, puis mesurer à nouveau toute la série.';
      } else if (echecs) {
        advice = 'Reprendre la graine en position ' + (v.trajets.indexOf(0)+1) + '. Distinguer une impasse de génération, un échec du joueur et une limite du test avant d’interpréter la médiane des réussites.';
      } else if (courts) {
        advice = 'Rejouer le trajet le plus court, en position ' + (v.trajets.indexOf(valides[0])+1) + '. Examiner les raccourcis qui sautent une décision importante et vérifier si le minimum choisi reste justifié.';
      } else {
        advice = 'Toutes les graines observées atteignent la cible. Comparer les décisions sur les deux parcours extrêmes pour repérer les détours vides, puis essayer des graines inédites.';
      }
      return {metrics:[
        ['Échecs',echecs,'graines'],
        ['Trajets aboutis trop courts',courts,'graines'],
        ['Minimum abouti',n ? valides[0] : 0,'m'],
        ['Médiane des réussites',mediane,'m'],
        ['Maximum abouti',n ? valides[n-1] : 0,'m'],
        ['Graines atteignant la cible',100*(n-courts)/v.trajets.length,'%']
      ],advice};
    }
  });

  function find(id) {
    ensure(cases.has(id), 'Mesure inconnue. Utiliser --liste.');
    return cases.get(id);
  }

  function example(id) {
    const m=find(id);
    const values=col=>Object.fromEntries(m.fields.map(f=>[f[0],JSON.parse(JSON.stringify(f[col]))]));
    return {version:1,id,source:'exemple',contexte:'',a:values(4),b:values(5)};
  }

  function record(data, keys, message){
    ensure(data && typeof data==='object' && !Array.isArray(data) &&
      Object.keys(data).length===keys.length && keys.every(k=>Object.prototype.hasOwnProperty.call(data,k)),message);
  }

  function evaluate(id, fields){
    const model=find(id);
    record(fields, model.fields.map(f=>f[0]), 'Paramètres manquants ou inattendus.');
    for(const [key,label,type,min] of model.fields){
      const list=type.endsWith('s'), vals=list?fields[key]:[fields[key]];
      ensure(Array.isArray(vals)&&vals.length>0&&vals.length<=1000, label+' — fournir 1 à 1 000 valeurs.');
      for(const n of vals){
        ensure(typeof n==='number' && Number.isFinite(n) && Math.abs(n)<=1e9 && n>=min &&
          (!type.startsWith('int')||Number.isSafeInteger(n)), label+' — vérifier le type et les bornes ('+
          (type.startsWith('int')?'entier':'nombre')+(min>=0?' ≥ '+min:' signé')+', maximum absolu 10⁹).');
      }
    }
    const result=model.calc(fields);
    ensure(result.metrics.every(m=>Number.isFinite(m[1])),'Résultat hors limites. Vérifier les unités.');
    return result;
  }

  function compare(input) {
    record(input,['version','id','source','contexte','a','b'],'Utiliser une paire de relevés exportée par l’atelier.');
    ensure(input.version===1 && ['exemple','estimation','simulation','jeu'].includes(input.source),'Provenance ou version invalide.');
    ensure(typeof input.contexte==='string' && input.contexte.length<=500,'Contexte limité à 500 caractères.');
    ensure(input.source!=='jeu'||input.contexte.trim().length>0,'Préciser la scène, les versions et le protocole de mesure en jeu.');
    const m=find(input.id);
    function run(side) {
      try { return evaluate(m.id,input[side]); }
      catch(e){throw new Error('Variante '+side.toUpperCase()+' — '+e.message);}
    }
    const a=run('a'),b=run('b');
    const changed=m.fields.filter(([k])=>JSON.stringify(input.a[k])!==JSON.stringify(input.b[k])).map(f=>f[1]);
    const note=changed.length===0?'Relevés identiques. Changer une donnée de B pour essayer une variante.':
      changed.length===1?'Un champ diffère. Garder les conditions de jeu comparables.':
      'Plusieurs champs diffèrent. On ne peut pas attribuer l’écart à une cause unique.';
    const deltas=b.metrics.map(([key,n,u],i)=>{
      ensure(a.metrics[i][0]===key&&a.metrics[i][2]===u&&Number.isFinite(n-a.metrics[i][1]),'Mesures incomparables.');
      return [key,n-a.metrics[i][1],u];
    });
    return {id:m.id,source:input.source,contexte:input.contexte,title:m.title,topic:m.topic,games:m.games,
      changed,note,a,b,deltas};
  }
  return {models:[...cases.values()],find,example,evaluate,compare};
})();

if(typeof module!=='undefined' && module.exports && typeof require==='function'){
  module.exports=AtlasLab;
  if(require.main===module){
    try{
      const fs=require('node:fs'),args=process.argv.slice(2);
      let result;
      if(args.length===1&&args[0]==='--liste'){
        result=AtlasLab.models.map(({id,title,topic,games,formula,fields})=>({id,title,topic,games,formula,fields}));
      }else if(args.length===2&&args[0]==='--exemple'){
        result=AtlasLab.example(args[1]);
      }else if(args.length===1&&!args[0].startsWith('-')){
        const st=fs.statSync(args[0]);
        if(!st.isFile()||st.size>1000000)throw new Error('Fichier JSON ordinaire attendu, maximum 1 Mo.');
        const raw=fs.readFileSync(args[0],'utf8').replace(/^\uFEFF/,'');
        result=AtlasLab.compare(JSON.parse(raw));
      }else throw new Error('node atlas_lab.js --liste | --exemple NOM | paire.json');
      process.stdout.write(JSON.stringify(result,null,2)+'\n');
    }catch(error){console.error(error.message);process.exitCode=2;}
  }
}
