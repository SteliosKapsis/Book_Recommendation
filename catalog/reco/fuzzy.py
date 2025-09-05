import numpy as np
import skfuzzy as fuzz
import skfuzzy.control as ctrl

# Universes
popularity = ctrl.Antecedent(np.arange(0, 1.01, 0.01), 'popularity')   # [0,1]
mean_rating = ctrl.Antecedent(np.arange(1, 5.01, 0.01), 'mean_rating')  # [1,5]
affinity    = ctrl.Antecedent(np.arange(0, 1.01, 0.01), 'affinity')     # [0,1]
recommend   = ctrl.Consequent(np.arange(0, 1.01, 0.01), 'recommend')    # [0,1]

# Memberships (συντηρητικές τριγωνικές/τραπεζοειδείς)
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

recommend['weak']   = fuzz.trapmf(recommend.universe, [0.0, 0.0, 0.25, 0.45])
recommend['fair']   = fuzz.trimf(recommend.universe, [0.3, 0.5, 0.7])
recommend['strong'] = fuzz.trapmf(recommend.universe, [0.55, 0.75, 1.0, 1.0])

rules = [
    ctrl.Rule(popularity['high'] & mean_rating['great'] & affinity['high'], recommend['strong']),
    ctrl.Rule(mean_rating['good'] & affinity['high'], recommend['strong']),
    ctrl.Rule(popularity['med'] & mean_rating['ok'] & affinity['med'], recommend['fair']),
    ctrl.Rule(popularity['low'] & mean_rating['poor'], recommend['weak']),
]

_system = ctrl.ControlSystem(rules)

def score(pop_norm: float, mean_r: float, aff: float) -> float:
    """
    Επιστρέφει recommend score ∈ [0,1] με centroid defuzzification.
    """
    try:
        # Clamp inputs to valid ranges
        pop_norm = max(0.0, min(1.0, float(pop_norm)))
        mean_r = max(1.0, min(5.0, float(mean_r)))
        aff = max(0.0, min(1.0, float(aff)))
        
        sim = ctrl.ControlSystemSimulation(_system)
        sim.input['popularity'] = pop_norm
        sim.input['mean_rating'] = mean_r
        sim.input['affinity'] = aff
        
        sim.compute()
        
        # Check if output exists
        if 'recommend' in sim.output:
            return float(sim.output['recommend'])
        else:
            # Fallback: simple weighted average
            return (pop_norm + (mean_r - 1) / 4 + aff) / 3
            
    except Exception as e:
        print(f"Fuzzy system error: {e}, inputs: pop={pop_norm}, rating={mean_r}, aff={aff}")
        # Fallback calculation
        return (pop_norm + (mean_r - 1) / 4 + aff) / 3
