import numpy as np
import skfuzzy as fuzz
import skfuzzy.control as ctrl
from skfuzzy import interp_membership


# Universes
popularity = ctrl.Antecedent(np.arange(0, 1.01, 0.01), 'popularity')   # [0,1]
mean_rating = ctrl.Antecedent(np.arange(1, 5.01, 0.01), 'mean_rating')  # [1,5]
affinity    = ctrl.Antecedent(np.arange(0, 1.01, 0.01), 'affinity')     # [0,1]
collab_score = ctrl.Antecedent(np.arange(1, 5.01, 0.01), 'collab_score') # [1,5]
recommend   = ctrl.Consequent(np.arange(0, 1.01, 0.01), 'recommend')    # [0,1]

# Memberships
popularity['low']  = fuzz.trapmf(popularity.universe, [0.0, 0.0, 0.2, 0.4])
popularity['med']  = fuzz.trimf(popularity.universe, [0.2, 0.5, 0.8])
popularity['high'] = fuzz.trapmf(popularity.universe, [0.6, 0.8, 1.0, 1.0])

mean_rating['poor']  = fuzz.trapmf(mean_rating.universe, [1.0, 1.0, 2.2, 2.8])
mean_rating['ok']    = fuzz.trimf(mean_rating.universe, [2.4, 3.0, 3.6])
mean_rating['good']  = fuzz.trimf(mean_rating.universe, [3.4, 4.0, 4.4])
mean_rating['great'] = fuzz.trapmf(mean_rating.universe, [4.2, 4.5, 5.0, 5.0])

affinity['low']  = fuzz.trapmf(affinity.universe, [0.0, 0.0, 0.2, 0.4])
affinity['med']  = fuzz.trimf(affinity.universe, [0.2, 0.5, 0.8])
affinity['high'] = fuzz.trapmf(affinity.universe, [0.6, 0.8, 1.0, 1.0])

collab_score['poor']  = fuzz.trapmf(collab_score.universe, [1.0, 1.0, 2.2, 2.8])
collab_score['ok']    = fuzz.trimf(collab_score.universe, [2.4, 3.0, 3.6])
collab_score['good']  = fuzz.trimf(collab_score.universe, [3.4, 4.0, 4.4])
collab_score['great'] = fuzz.trapmf(collab_score.universe, [4.2, 4.5, 5.0, 5.0])

recommend['weak']   = fuzz.trapmf(recommend.universe, [0.0, 0.0, 0.25, 0.45])
recommend['fair']   = fuzz.trimf(recommend.universe, [0.3, 0.5, 0.7])
recommend['strong'] = fuzz.trapmf(recommend.universe, [0.55, 0.75, 1.0, 1.0])

rules = [
    ctrl.Rule(collab_score['great'], recommend['strong']),
    ctrl.Rule(collab_score['good'] & mean_rating['great'], recommend['strong']),
    ctrl.Rule(collab_score['good'] & affinity['high'], recommend['strong']),
    ctrl.Rule(collab_score['ok'] & mean_rating['good'], recommend['fair']),
    ctrl.Rule(collab_score['ok'] & affinity['med'], recommend['fair']),
    ctrl.Rule(collab_score['poor'], recommend['weak']),
    ctrl.Rule(mean_rating['great'] & affinity['high'], recommend['strong']),
    ctrl.Rule(popularity['high'] & mean_rating['great'], recommend['strong']),
    ctrl.Rule(popularity['med'] & mean_rating['ok'] & affinity['med'], recommend['fair']),
    ctrl.Rule(popularity['low'] & mean_rating['poor'], recommend['weak']),
    ctrl.Rule(affinity['low'] & collab_score['poor'], recommend['weak']),
    ctrl.Rule(affinity['low'] & collab_score['ok'], recommend['weak']),
    ctrl.Rule(affinity['low'] & collab_score['good'], recommend['fair']),
    ctrl.Rule(affinity['med'] & collab_score['poor'], recommend['weak']),
    ctrl.Rule(affinity['high'] & collab_score['poor'], recommend['fair']),
    ctrl.Rule(popularity['high'] & mean_rating['good'] & affinity['med'] & collab_score['good'], recommend['fair']),
    ctrl.Rule(popularity['high'] & mean_rating['good'] & affinity['high'] & collab_score['good'], recommend['strong']),
    ctrl.Rule(popularity['high'] & mean_rating['good'] & affinity['med'] & collab_score['ok'], recommend['fair']),
    ctrl.Rule(popularity['high'] & mean_rating['good'] & affinity['high'] & collab_score['ok'], recommend['fair']),
    ctrl.Rule(popularity['high'] & mean_rating['good'] & affinity['med'] & collab_score['poor'], recommend['weak']),
    ctrl.Rule(popularity['high'] & mean_rating['good'] & affinity['high'] & collab_score['poor'], recommend['fair']),
    ctrl.Rule(popularity['high'] & mean_rating['good'] & affinity['med'] & collab_score['great'], recommend['strong']),
    ctrl.Rule(popularity['high'] & mean_rating['good'] & affinity['high'] & collab_score['great'], recommend['strong']),
    ctrl.Rule(popularity['high'] & mean_rating['ok'] & affinity['high'] & collab_score['ok'], recommend['fair']),
    ctrl.Rule(popularity['high'] & mean_rating['ok'] & affinity['high'] & collab_score['poor'], recommend['weak']),
    ctrl.Rule(popularity['high'] & mean_rating['ok'] & affinity['high'] & collab_score['good'], recommend['fair']),
    ctrl.Rule(popularity['high'] & mean_rating['ok'] & affinity['high'] & collab_score['great'], recommend['strong']),
    ctrl.Rule(popularity['high'] & mean_rating['ok'] & affinity['med'] & collab_score['ok'], recommend['fair']),
    ctrl.Rule(popularity['high'] & mean_rating['ok'] & affinity['med'] & collab_score['poor'], recommend['weak']),
    ctrl.Rule(popularity['high'] & mean_rating['ok'] & affinity['med'] & collab_score['good'], recommend['fair']),
    ctrl.Rule(popularity['high'] & mean_rating['ok'] & affinity['med'] & collab_score['great'], recommend['strong']),
]

_system = ctrl.ControlSystem(rules)

def score(pop_norm: float, mean_r: float, aff: float, collab: float) -> float:
    """
    Fuzzy score with collaborative input.
    """
    pop_norm = max(0.0, min(1.0, float(pop_norm)))
    mean_r = max(1.0, min(5.0, float(mean_r)))
    aff = max(0.0, min(1.0, float(aff)))
    collab = max(1.0, min(5.0, float(collab)))
    sim = ctrl.ControlSystemSimulation(_system)
    sim.input['popularity'] = pop_norm
    sim.input['mean_rating'] = mean_r
    sim.input['affinity'] = aff
    sim.input['collab_score'] = collab
    sim.compute()
    try:
        return float(sim.output['recommend'])
    except KeyError:
        print(f"[Fuzzy] No rule fired for: pop={pop_norm}, mean_r={mean_r}, aff={aff}, collab={collab}")
        print("Memberships:")
        print("popularity:", {k: interp_membership(popularity.universe, popularity.terms[k].mf, pop_norm) for k in popularity.terms})
        print("mean_rating:", {k: interp_membership(mean_rating.universe, mean_rating.terms[k].mf, mean_r) for k in mean_rating.terms})
        print("affinity:", {k: interp_membership(affinity.universe, affinity.terms[k].mf, aff) for k in affinity.terms})
        print("collab_score:", {k: interp_membership(collab_score.universe, collab_score.terms[k].mf, collab) for k in collab_score.terms})
        return 0.0