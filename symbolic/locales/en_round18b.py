"""English for round 18, part B: fluids (Bernoulli, Torricelli, continuity, drag, terminal velocity, Poiseuille), materials
and mechanics (stress and strain, beam deflection, second moment of area, gears, pulleys and levers, spring-mass
oscillator), electromagnetism (induced emf, charged particle in a magnetic field), modern physics (hydrogen atom,
Heisenberg uncertainty, Compton scattering, particle in a box), heat conduction, Nernst equation for a couple and VSEPR."""

EN = {
    # ---- Bernoulli, Torricelli, continuity
    'théorème de Bernoulli': "Bernoulli's principle",
    'P : pression (Pa), ρ : masse volumique (kg/m³), v : vitesse (m/s), z : altitude (m), g = 9,81 m/s².':
        'P: pressure (Pa), ρ: density (kg/m³), v: speed (m/s), z: height (m), g = 9.81 m/s².',
    "Fluide parfait et incompressible, écoulement permanent, le long d'une ligne de courant.":
        'Ideal incompressible fluid, steady flow, along a streamline.',
    'Avec la conservation du débit A₁ v₁ = A₂ v₂, la pression baisse là où la conduite se resserre (effet Venturi).':
        'With the continuity equation A₁ v₁ = A₂ v₂, the pressure drops where the pipe narrows (Venturi effect).',
    'Donnez trois des quatre grandeurs P₁, P₂, v₁, v₂ (ou deux vitesses par les sections), par ex. « équation de Bernoulli v1 = 2 m/s, v2 = 6 m/s, P1 = 200 kPa ».':
        'Give three of the four quantities P₁, P₂, v₁, v₂ (or the speeds through the cross-sections), e.g. "Bernoulli equation v1 = 2 m/s v2 = 6 m/s P1 = 200 kPa".',
    'Pas de solution physique : la pression obtenue serait négative. Vérifiez les données.':
        'No physical solution: the pressure would be negative. Check the data.',
    'Pression P₁': 'Pressure P₁',
    'Pression P₂': 'Pressure P₂',
    'Vitesse v₁': 'Speed v₁',
    'Vitesse v₂': 'Speed v₂',
    'différence de pression P₁ − P₂': 'pressure difference P₁ − P₂',
    'pression dynamique ½ ρ v₁²': 'dynamic pressure ½ ρ v₁²',
    'pression dynamique ½ ρ v₂²': 'dynamic pressure ½ ρ v₂²',
    'débit volumique Q = A₁ v₁': 'volumetric flow rate Q = A₁ v₁',
    'fluide': 'fluid',
    'Fluide parfait et incompressible, écoulement permanent.': 'Ideal incompressible fluid, steady flow.',
    'loi de Torricelli': "Torricelli's law",
    "Vitesse d'écoulement": 'Efflux speed',
    "Donnez la hauteur de liquide au-dessus de l'orifice, par ex. « vitesse de vidange de Torricelli hauteur 5 m ».":
        'Give the height of liquid above the hole, e.g. "Torricelli\'s law height 5 m".',
    'débit théorique Q = s v': 'theoretical flow rate Q = s v',
    "Même vitesse qu'une chute libre de hauteur h ; orifice petit devant la surface libre, fluide parfait, %(g)s.":
        'Same speed as a free fall from height h; hole small compared with the free surface, ideal fluid, %(g)s.',
    "En pratique, la contraction du jet réduit le débit d'environ 40 % (coefficient de décharge ≈ 0,6).":
        'In practice the contraction of the jet cuts the flow rate by about 40% (discharge coefficient ≈ 0.6).',
    'équation de continuité': 'continuity equation',
    'Fluide incompressible : le débit volumique se conserve, la vitesse augmente quand la section diminue.':
        'Incompressible fluid: the volumetric flow rate is conserved, so the speed rises where the cross-section shrinks.',
    'Donnez deux sections (ou deux diamètres) et une vitesse, par ex. « équation de continuité section 10 cm², vitesse 2 m/s, section 5 cm² ».':
        'Give two cross-sections (or two diameters) and a speed, e.g. "continuity equation area 10 cm², speed 2 m/s, area 5 cm²".',
    'rapport des sections A₁/A₂': 'area ratio A₁/A₂',
    # ---- drag and terminal velocity
    'force de traînée': 'drag force',
    'Force de traînée': 'Drag force',
    'Donnez Cd, la surface frontale et la vitesse, par ex. « force de traînée Cd = 0.3, A = 2 m², v = 30 m/s, air ».':
        'Give Cd, the frontal area and the speed, e.g. "drag force Cd = 0.3 A = 2 m^2 v = 30 m/s air".',
    'puissance dissipée P = F v': 'power dissipated P = F v',
    'La traînée croît comme le carré de la vitesse : doubler v multiplie F par 4 et la puissance par 8.':
        'Drag grows as the square of the speed: doubling v multiplies F by 4 and the power by 8.',
    'vitesse limite': 'terminal velocity',
    'Vitesse limite': 'Terminal velocity',
    "Le poids est équilibré par la traînée ½ ρ Cd A v² (poussée d'Archimède négligée).":
        'The weight is balanced by the drag ½ ρ Cd A v² (buoyancy neglected).',
    'Cd = 1 supposé (corps non profilé).': 'Cd = 1 assumed (bluff body).',
    "Donnez le diamètre et la matière de la sphère, par ex. « vitesse limite d'une bille d'acier de 1 cm dans l'eau ».":
        'Give the diameter and the material of the sphere, e.g. "terminal velocity of a 1 cm steel ball in water".',
    'sphère': 'sphere',
    'Précisez la matière (acier, verre, plomb…) ou la masse volumique de la sphère, par ex. « ρ = 7850 kg/m³ ».':
        'Give the material (steel, glass, lead…) or the density of the sphere, e.g. "ρ = 7850 kg/m³".',
    'La sphère a la même masse volumique que le fluide : elle reste en équilibre.':
        'The sphere has the same density as the fluid: it stays in equilibrium.',
    "vitesse limite d'une sphère": 'terminal velocity of a sphere',
    'Régime de Stokes (Re < 1) : traînée visqueuse F = 3π μ d v.': 'Stokes regime (Re < 1): viscous drag F = 3π μ d v.',
    'Régime de Newton (Re > 1000) : traînée quadratique, Cd ≈ 0,47 pour une sphère.':
        'Newton regime (Re > 1000): quadratic drag, Cd ≈ 0.47 for a sphere.',
    'Régime intermédiaire (1 < Re < 1000) : corrélation de Schiller-Naumann, résolue numériquement.':
        'Intermediate regime (1 < Re < 1000): Schiller-Naumann correlation, solved numerically.',
    'nombre de Reynolds Re = ρf v d / μ': 'Reynolds number Re = ρf v d / μ',
    "La loi de Stokes donnerait %(v)s m/s, mais avec Re ≫ 1 elle ne s'applique pas.":
        "Stokes' law would give %(v)s m/s, but it does not apply with Re ≫ 1.",
    'La sphère est moins dense que le fluide : elle remonte à cette vitesse.': 'The sphere is less dense than the fluid: it rises at this speed.',
    "Fluide : %(f)s, ρ = %(r)s kg/m³, μ = %(m)s Pa·s ; poussée d'Archimède incluse ; %(g)s.":
        'Fluid: %(f)s, ρ = %(r)s kg/m³, μ = %(m)s Pa·s; buoyancy included; %(g)s.',
    # ---- Poiseuille
    'vitesse moyenne v = Q / (π r²)': 'mean speed v = Q / (π r²)',
    'nombre de Reynolds Re = ρ v D / η': 'Reynolds number Re = ρ v D / η',
    "Re < 2000 : écoulement laminaire, la loi de Poiseuille s'applique.": "Re < 2000: laminar flow, Poiseuille's law applies.",
    "Re > 2000 : l'écoulement n'est plus laminaire, la loi de Poiseuille surestime le débit.":
        "Re > 2000: the flow is no longer laminar, Poiseuille's law overestimates the flow rate.",
    # ---- stress and strain
    'Donnez la force et la section, par ex. « contrainte et déformation F = 10 kN, section 1 cm², E = 200 GPa, L = 2 m ».':
        'Give the force and the cross-section, e.g. "stress and strain F = 10 kN area 1 cm^2 E = 200 GPa L = 2 m".',
    'contrainte et déformation': 'stress and strain',
    'Contrainte': 'Stress',
    'section S = π d²/4': 'cross-section S = π d²/4',
    'déformation ε = σ/E': 'strain ε = σ/E',
    'allongement relatif': 'relative elongation',
    'allongement ΔL = ε L': 'elongation ΔL = ε L',
    'déformation ε = ΔL/L': 'strain ε = ΔL/L',
    "module d'Young E = σ/ε": "Young's modulus E = σ/ε",
    "Loi de Hooke σ = E ε, valable dans le domaine élastique (sous la limite d'élasticité, ≈ 250 MPa pour un acier courant).":
        "Hooke's law σ = E ε, valid in the elastic range (below the yield strength, ≈ 250 MPa for mild steel).",
    'E = %(e)s pour ce matériau (valeur typique).': 'E = %(e)s for this material (typical value).',
    # ---- second moment of area
    "Précisez la section et ses dimensions, par ex. « moment quadratique d'une section rectangulaire b = 10 cm, h = 20 cm » ou « … circulaire D = 5 cm ».":
        'Give the cross-section and its dimensions, e.g. "second moment of area of a rectangle b = 10 cm h = 20 cm" or "… circular section D = 5 cm".',
    'moment quadratique': 'second moment of area',
    'Moment quadratique': 'Second moment of area',
    "autour de l'autre axe (h b³/12)": 'about the other axis (h b³/12)',
    "autour de l'axe vertical": 'about the vertical axis',
    'module de flexion W = I / v (v : distance à la fibre extrême)': 'section modulus W = I / c (c: distance to the extreme fibre)',
    'aire de la section': 'cross-sectional area',
    'rayon de giration i = √(I/S)': 'radius of gyration r = √(I/A)',
    'moment quadratique polaire J = 2 I (torsion)': 'polar second moment J = 2 I (torsion)',
    "Moment quadratique (inertie de flexion) par rapport à l'axe neutre horizontal passant par le centre de gravité ; il ne dépend pas de la masse.":
        'Second moment of area (bending inertia) about the horizontal neutral axis through the centroid; it does not depend on mass.',
    # ---- beams
    "Précisez le type de poutre : console (encastrée à une extrémité) ou sur deux appuis, par ex. « flèche d'une poutre console F = 1 kN, L = 2 m, E = 200 GPa, I = 8e-6 m^4 ».":
        'Give the type of beam: cantilever (fixed at one end) or simply supported, e.g. "cantilever beam deflection F = 1 kN L = 2 m E = 200 GPa I = 8e-6 m^4".',
    "Il manque %(p)s : donnez la charge, la longueur L, le module E et le moment quadratique I, par ex. « flèche d'une poutre console F = 1 kN, L = 2 m, E = 200 GPa, I = 8e-6 m^4 ».":
        'Missing %(p)s: give the load, the length L, the modulus E and the second moment of area I, e.g. "cantilever beam deflection F = 1 kN L = 2 m E = 200 GPa I = 8e-6 m^4".',
    'console, charge uniformément répartie': 'cantilever, uniformly distributed load',
    'deux appuis, charge uniformément répartie': 'simply supported, uniformly distributed load',
    "console, force à l'extrémité libre": 'cantilever, point load at the free end',
    'deux appuis, force au milieu': 'simply supported, point load at mid-span',
    "flèche d'une poutre": 'beam deflection',
    'Flèche maximale': 'Maximum deflection',
    'moment fléchissant maximal': 'maximum bending moment',
    'rapport L / f': 'span-to-deflection ratio L / δ',
    "Réactions d'appui : la moitié de la charge sur chaque appui.": 'Support reactions: half the load on each support.',
    'Petites déformations, matériau élastique linéaire, poids propre négligé.': 'Small deflections, linear elastic material, self-weight neglected.',
    # ---- gears, pulleys, levers
    'Donnez les nombres de dents des deux roues, par ex. « rapport de transmission engrenages 20 dents et 60 dents ».':
        'Give the numbers of teeth of both gears, e.g. "gear ratio 20 teeth and 60 teeth".',
    'transmission par courroie': 'belt drive',
    'engrenage': 'gear pair',
    'Rapport de transmission': 'Gear ratio',
    'Réducteur : la roue menée tourne %(k)s fois moins vite et son couple est multiplié par %(k)s.':
        'Reduction: the driven gear turns %(k)s times slower and its torque is multiplied by %(k)s.',
    'Multiplicateur : la roue menée tourne %(k)s fois plus vite et son couple est divisé par %(k)s.':
        'Step-up: the driven gear turns %(k)s times faster and its torque is divided by %(k)s.',
    'Rapport 1 : même vitesse, même couple.': 'Ratio 1: same speed, same torque.',
    'vitesse de la roue menée (entrée %(w)s)': 'speed of the driven gear (input %(w)s)',
    'couple de sortie (entrée %(c)s, rendement 100 %%)': 'output torque (input %(c)s, 100%% efficiency)',
    'Roues intermédiaires (folles) : elles changent le sens de rotation mais pas le rapport.':
        'Intermediate (idler) gears change the direction of rotation but not the ratio.',
    'Sans pertes : la puissance C ω se conserve ; avec un rendement η, le couple de sortie est multiplié par η.':
        'Without losses the power T ω is conserved; with an efficiency η the output torque is multiplied by η.',
    'Deux roues extérieures tournent en sens inverse.': 'Two external gears turn in opposite directions.',
    "Donnez les deux bras de levier, par ex. « avantage mécanique d'un levier bras moteur 2 m, bras résistant 0.5 m ».":
        'Give both lever arms, e.g. "mechanical advantage of a lever effort arm 2 m load arm 0.5 m".',
    'levier': 'lever',
    'Avantage mécanique': 'Mechanical advantage',
    'force à exercer': 'effort needed',
    "Équilibre des moments par rapport au point d'appui (pivot).": 'Balance of moments about the fulcrum.',
    "Donnez le nombre de brins porteurs, par ex. « avantage mécanique d'un palan à 4 brins ».":
        'Give the number of supporting strands, e.g. "mechanical advantage of a block and tackle with 4 strands".',
    'Nombre de brins non valable.': 'Invalid number of strands.',
    'palan': 'block and tackle',
    'force à exercer (palan idéal)': 'effort needed (ideal block and tackle)',
    'longueur de corde à tirer pour lever de %(h)s': 'rope to pull to lift by %(h)s',
    'Palan idéal (poulies sans frottement ni masse) : la force est divisée par n, mais il faut tirer n fois plus de corde ; le travail est le même.':
        'Ideal block and tackle (massless, frictionless pulleys): the force is divided by n but n times more rope must be pulled; the work is the same.',
    'n compte les brins qui soutiennent la poulie mobile (pour un palan classique, autant que de poulies).':
        'n counts the strands supporting the moving block (for a usual tackle, as many as there are pulleys).',
    # ---- spring-mass oscillator
    "Donnez la masse et la raideur, par ex. « période d'un ressort masse 0.5 kg, k = 200 N/m ».":
        'Give the mass and the spring constant, e.g. "period of a spring mass 0.5 kg k = 200 N/m".',
    'oscillateur masse-ressort': 'mass-spring oscillator',
    'Période propre': 'Natural period',
    'fréquence propre f₀ = 1/T₀': 'natural frequency f₀ = 1/T₀',
    'pulsation ω₀ = √(k/m)': 'angular frequency ω₀ = √(k/m)',
    'vitesse maximale A ω₀': 'maximum speed A ω₀',
    'accélération maximale A ω₀²': 'maximum acceleration A ω₀²',
    'énergie mécanique ½ k A²': 'mechanical energy ½ k A²',
    "Oscillations libres non amorties ; la période ne dépend pas de l'amplitude.": 'Free undamped oscillations; the period does not depend on the amplitude.',
    'énergie élastique ½ k x²': 'elastic energy ½ k x²',
    'Poids de la masse suspendue : F = m g, %(g)s.': 'Weight of the hanging mass: F = m g, %(g)s.',
    # ---- induction
    'tige en mouvement dans un champ magnétique': 'rod moving in a magnetic field',
    'Force électromotrice induite': 'Induced emf',
    'courant induit I = e/R': 'induced current I = e/R',
    'Tige perpendiculaire au champ et à sa vitesse (rails de Laplace).': 'Rod perpendicular to the field and to its velocity (sliding rod on rails).',
    'Donnez le nombre de spires, la variation de flux et sa durée, par ex. « force électromotrice induite N = 100, ΔΦ = 0.02 Wb en 0.1 s ».':
        'Give the number of turns, the change of flux and its duration, e.g. "induced emf N = 100 flux change 0.02 Wb in 0.1 s".',
    'loi de Faraday': "Faraday's law",
    'valeur absolue |e|': 'magnitude |e|',
    'courant induit I = |e|/R (R = %(r)s)': 'induced current I = |e|/R (R = %(r)s)',
    "Le signe moins traduit la loi de Lenz : le courant induit s'oppose à la variation du flux qui lui donne naissance.":
        "The minus sign expresses Lenz's law: the induced current opposes the change of flux that produces it.",
    'Valeur moyenne sur Δt ; Φ = B S cos θ en webers (Wb).': 'Average over Δt; Φ = B S cos θ in webers (Wb).',
    # ---- charged particle in a magnetic field
    'Précisez la particule (électron, proton, particule α) ou sa masse et sa charge.': 'Name the particle (electron, proton, alpha particle) or give its mass and charge.',
    'particule': 'particle',
    "Le neutron n'a pas de charge : sa trajectoire n'est pas courbée par le champ magnétique.":
        'The neutron has no charge: its path is not bent by the magnetic field.',
    "Donnez la vitesse (ou l'énergie cinétique) de la particule, par ex. « v = 1e6 m/s ».":
        'Give the speed (or the kinetic energy) of the particle, e.g. "v = 1e6 m/s".',
    'particule chargée dans un champ magnétique uniforme': 'charged particle in a uniform magnetic field',
    'Rayon de la trajectoire': 'Radius of the path',
    'fréquence cyclotron f = |q| B / (2π m)': 'cyclotron frequency f = |q| B / (2π m)',
    'période T = 2π m / (|q| B)': 'period T = 2π m / (|q| B)',
    'pulsation ω = |q| B / m': 'angular frequency ω = |q| B / m',
    'force de Lorentz F = |q| v B': 'Lorentz force F = |q| v B',
    'v dépasse 10 % de c : un calcul relativiste (R = γ m v / (|q| B)) est plus juste.':
        'v exceeds 10% of c: a relativistic calculation (R = γ m v / (|q| B)) is more accurate.',
    'Vitesse perpendiculaire au champ : mouvement circulaire uniforme ; la période ne dépend pas de la vitesse.':
        'Velocity perpendicular to the field: uniform circular motion; the period does not depend on the speed.',
    # ---- hydrogen atom
    'visible, violet': 'visible, violet',
    'visible, bleu': 'visible, blue',
    'visible, vert': 'visible, green',
    'visible, jaune': 'visible, yellow',
    'visible, orange': 'visible, orange',
    'visible, rouge': 'visible, red',
    "atome d'hydrogène, transition": 'hydrogen atom, transition',
    'émission': 'emission',
    'absorption': 'absorption',
    'énergie du photon |ΔE| = 13,6 (1/n₁² − 1/n₂²)': 'photon energy |ΔE| = 13.6 (1/n₁² − 1/n₂²)',
    'énergie du photon en joules': 'photon energy in joules',
    'fréquence ν = c / λ': 'frequency ν = c / λ',
    'Série de %(s)s (niveau inférieur n = %(n)s).': '%(s)s series (lower level n = %(n)s).',
    "Émission : l'électron descend de n = %(a)s à n = %(b)s et un photon est émis.":
        'Emission: the electron drops from n = %(a)s to n = %(b)s and a photon is emitted.',
    "Absorption : un photon fait monter l'électron de n = %(a)s à n = %(b)s.":
        'Absorption: a photon raises the electron from n = %(a)s to n = %(b)s.',
    "R_H = 1,0968 × 10⁷ m⁻¹ ; longueur d'onde dans le vide.": 'R_H = 1.0968 × 10⁷ m⁻¹; wavelength in vacuum.',
    "série de %(s)s de l'hydrogène": 'hydrogen %(s)s series',
    'Raies': 'Lines',
    'La dernière ligne est la limite de la série (ionisation depuis n = %(n)s).': 'The last row is the series limit (ionization from n = %(n)s).',
    "atome d'hydrogène": 'hydrogen atom',
    'Énergie du niveau': 'Energy of the level',
    "rayon de l'orbite de Bohr r = n² a₀": 'Bohr orbit radius r = n² a₀',
    "énergie d'ionisation depuis ce niveau": 'ionization energy from this level',
    "niveaux d'énergie de l'atome d'hydrogène": 'energy levels of the hydrogen atom',
    "Niveaux d'énergie": 'Energy levels',
    "énergie d'ionisation (depuis n = 1)": 'ionization energy (from n = 1)',
    'rayon de Bohr a₀': 'Bohr radius a₀',
    "Modèle de Bohr : niveaux quantifiés ; E = 0 correspond à l'électron libéré (ionisation).":
        'Bohr model: quantized levels; E = 0 is the freed electron (ionization).',
    "Énergie d'ionisation": 'Ionization energy',
    "longueur d'onde maximale du photon ionisant (limite de Lyman)": 'longest wavelength of an ionizing photon (Lyman limit)',
    'Depuis le niveau fondamental n = 1 ; depuis le niveau n, il faut 13,6/n² eV.': 'From the ground state n = 1; from level n, 13.6/n² eV is needed.',
    'conductivité thermique': 'thermal conductivity',
    'Conductivité thermique': 'Thermal conductivity',
    'Valeur typique vers 20 °C ; elle varie avec la composition et la température.': 'Typical value near 20 °C; it varies with composition and temperature.',
    # ---- Heisenberg
    "principe d'incertitude de Heisenberg": 'Heisenberg uncertainty principle',
    'ħ = h/(2π) ≈ 1,0546 × 10⁻³⁴ J·s ; on ne peut pas connaître à la fois exactement la position et la quantité de mouvement.':
        'ħ = h/(2π) ≈ 1.0546 × 10⁻³⁴ J·s; position and momentum cannot both be known exactly.',
    "Donnez l'incertitude sur la position, par ex. « principe d'incertitude de Heisenberg Δx = 1e-10 m pour un électron ».":
        'Give the position uncertainty, e.g. "Heisenberg uncertainty electron Δx = 1e-10 m".',
    'Incertitude minimale sur la quantité de mouvement': 'Minimum momentum uncertainty',
    'incertitude minimale sur la vitesse Δv = Δp / m': 'minimum speed uncertainty Δv = Δp / m',
    'énergie cinétique minimale associée (Δp)²/(2m)': 'corresponding minimum kinetic energy (Δp)²/(2m)',
    "Δv est relativiste : l'estimation n'est qu'un ordre de grandeur.": 'Δv is relativistic: the estimate is only an order of magnitude.',
    'ħ = h/(2π) ≈ 1,0546 × 10⁻³⁴ J·s ; avec la forme Δx Δp ≳ h, on obtient un ordre de grandeur environ 12 fois plus grand.':
        'ħ = h/(2π) ≈ 1.0546 × 10⁻³⁴ J·s; the form Δx Δp ≳ h gives an order of magnitude about 12 times larger.',
    'relation temps-énergie': 'energy-time relation',
    "Incertitude minimale sur l'énergie": 'Minimum energy uncertainty',
    'largeur en fréquence ΔE / h': 'frequency width ΔE / h',
    # ---- Compton
    "longueur d'onde de Compton de l'électron": 'Compton wavelength of the electron',
    "Longueur d'onde de Compton": 'Compton wavelength',
    "Donnez l'angle de diffusion, par ex. « effet Compton à 90° » ou « décalage Compton θ = 60°, λ = 71 pm ».":
        'Give the scattering angle, e.g. "Compton shift at 90 degrees" or "Compton shift θ = 60°, λ = 71 pm".',
    'effet Compton': 'Compton scattering',
    'Décalage Compton': 'Compton shift',
    "longueur d'onde diffusée λ′": 'scattered wavelength λ′',
    'énergie du photon diffusé': 'energy of the scattered photon',
    "énergie cinétique de l'électron de recul": 'kinetic energy of the recoil electron',
    "longueur d'onde de Compton de l'électron h/(me c)": 'Compton wavelength of the electron h/(me c)',
    "Le décalage ne dépend que de l'angle ; il est maximal (2 h/(me c) ≈ 4,85 pm) pour une rétrodiffusion à 180°.":
        'The shift depends only on the angle; it is largest (2 h/(me c) ≈ 4.85 pm) for backscattering at 180°.',
    # ---- particle in a box
    'particule dans une boîte': 'particle in a box',
    "Puits infini de largeur L : énergies quantifiées, croissant comme n² ; l'énergie minimale n'est pas nulle.":
        'Infinite well of width L: quantized energies growing as n²; the lowest energy is not zero.',
    'énergie fondamentale E₁': 'ground-state energy E₁',
    "longueur d'onde de la transition 2 → 1": 'wavelength of the 2 → 1 transition',
    'Puits infini à une dimension ; les énergies croissent comme n² et diminuent comme 1/L².':
        'One-dimensional infinite well; the energies grow as n² and fall as 1/L².',
    # ---- heat conduction
    "Donnez l'épaisseur, la conductivité λ, la surface et l'écart de température, par ex. « conduction thermique mur 20 cm, λ = 0.8 W/(m·K), 10 m², ΔT = 20 K ».":
        'Give the thickness, the conductivity k, the area and the temperature difference, e.g. "heat conduction through a wall 20 cm thick k = 0.8 area 10 m^2 ΔT = 20 K".',
    'conduction thermique à travers une paroi': 'heat conduction through a wall',
    'Flux thermique': 'Heat flow',
    'résistance thermique Rth = e/(λ S)': 'thermal resistance Rth = e/(k A)',
    'densité de flux φ = Φ/S': 'heat flux φ = Φ/A',
    'énergie perdue en 24 h': 'energy lost in 24 h',
    'Densité de flux thermique': 'Heat flux',
    'Résistance thermique': 'Thermal resistance',
    'Résistance thermique surfacique': 'Thermal resistance per unit area',
    'coefficient de transmission U = λ/e (sans les échanges de surface)': 'U-value U = k/e (without surface resistances)',
    'Loi de Fourier en régime permanent, paroi plane homogène ; la chaleur va du chaud vers le froid.':
        "Fourier's law in steady state, homogeneous flat wall; heat flows from hot to cold.",
    # ---- Nernst equation for a couple
    'Donnez la concentration de chaque ion du couple, par ex. « équation de Nernst Cu2+/Cu E° = 0.34 V, [Cu2+] = 0.01 M ».':
        'Give the concentration of each ion of the couple, e.g. "Nernst equation Cu2+/Cu E0 = 0.34 V [Cu2+] = 0.01 M".',
    'Les concentrations doivent être positives.': 'The concentrations must be positive.',
    'Demi-équation': 'Half-reaction',
    'n = %(n)s électron(s) échangé(s)': 'n = %(n)s electron(s) transferred',
    'Quotient de réaction de la réduction Q = %(q)s.': 'Reaction quotient of the reduction Q = %(q)s.',
    'Le métal solide a une activité égale à 1.': 'The solid metal has an activity of 1.',
    'T = %(t)s K ; F = 96 485 C/mol, R = 8,314 J/(mol·K).': 'T = %(t)s K; F = 96,485 C/mol, R = 8.314 J/(mol·K).',
    # ---- VSEPR
    'Donnez la formule de la molécule, par ex. « géométrie VSEPR de NH3 ».': 'Give the formula of the molecule, e.g. "VSEPR shape of NH3".',
    'Formule non reconnue : %(f)s.': 'Formula not recognized: %(f)s.',
    "Le modèle VSEPR n'est proposé ici que pour les éléments des blocs s et p usuels.": 'The VSEPR model is offered here only for the usual s- and p-block elements.',
    'Il faut au moins deux atomes.': 'At least two atoms are needed.',
    "Plusieurs atomes centraux : le modèle VSEPR s'applique à chaque atome séparément (une molécule à un seul atome central est attendue ici).":
        'Several central atoms: VSEPR applies to each atom separately (a molecule with a single central atom is expected here).',
    "Structure de Lewis inhabituelle pour %(f)s : le décompte simple des électrons ne s'applique pas.":
        'Unusual Lewis structure for %(f)s: the simple electron count does not apply.',
    "Plus de six domaines électroniques autour de l'atome central : non traité.": 'More than six electron domains around the central atom: not handled.',
    'Géométrie': 'Geometry',
    'notation VSEPR : %(x)s atome(s) lié(s), %(e)s doublet(s) non liant(s)': 'VSEPR notation: %(x)s bonded atom(s), %(e)s lone pair(s)',
    '%(n)s domaines électroniques : figure de répulsion %(f)s, hybridation %(h)s.': '%(n)s electron domains: %(f)s electron geometry, %(h)s hybridization.',
    'Angle de liaison : %(a)s': 'Bond angle: %(a)s',
    'Électrons de valence de %(c)s : %(v)s': 'Valence electrons of %(c)s: %(v)s',
    "Ion : la notion de molécule polaire ne s'applique pas directement.": 'Ion: the notion of a polar molecule does not apply directly.',
    'Molécule apolaire : les moments dipolaires des liaisons se compensent.': 'Nonpolar molecule: the bond dipoles cancel out.',
    'Molécule polaire.': 'Polar molecule.',
    "Nombre impair d'électrons : un électron célibataire compte comme un domaine (radical).": 'Odd number of electrons: a single unpaired electron counts as a domain (radical).',
    'Modèle VSEPR (Gillespie) : les doublets liants et non liants se repoussent ; les doublets non liants referment les angles. Liaisons doubles comptées pour O et S terminaux, triple pour N.':
        'VSEPR (Gillespie) model: bonding pairs and lone pairs repel each other; lone pairs squeeze the bond angles. Double bonds counted for terminal O and S, triple for N.',
}
