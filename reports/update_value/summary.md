# Waiting for the next weather update: value of information on held-out winters

1120 first decisions (the test scenarios of reports/final_eval).

## pooled_rolling (1000 decisions)

- Next report at or above minimums in 79.8% of cases; median 24 min until it was issued; expected wait in the model 23.6 min.
- Forecast of the update, Brier (log-loss): agent 0.0815 (0.294), report-to-report baseline 0.0847 (0.2986), persistence 0.102 (0.7055). Agent minus baseline Brier: -0.0030 [-0.008, 0.002].
- Reliability (agent): 0.0-0.2: p 0.088 vs 0.2 (n 130); 0.2-0.4: p 0.28 vs 0.278 (n 54); 0.4-0.6: p 0.456 vs 0.5 (n 20); 0.6-0.8: p 0.723 vs 0.667 (n 12); 0.8-1.0: p 0.949 vs 0.943 (n 784)
- VPI of the update > $1 in 223 decisions (mean $2253.0); mean cost of waiting $4123.0.
- Choices: {'PROCEED': 764, 'REROUTE': 108, 'WAIT': 75, 'WAIT_FOR_UPDATE': 53}; the myopic rule VPI > cost picks waiting in 0.
- The model prefers holding for the update (WAIT or WAIT_FOR_UPDATE) in 128 decisions. Predicted vs realized gain of holding (cost of the best immediate action minus cost of holding for the update): -20,000 to -5,000: -6,997 vs -15,571 (n 513); -5,000 to 0: -3,455 vs -14,670 (n 359); 0 to inf: 6,662 vs 5,561 (n 128)
- Realized gain of holding for the update, when chosen: {'mean': 5561.103, 'ci95': [1960.861, 9262.378], 'p_bootstrap': 0.0016}; when not chosen: {'mean': -15199.834, 'ci95': [-16444.021, -13966.206], 'p_bootstrap': 0.0}.
- Following the update analysis at the first decision, minus the full agent: {'mean': -77.413, 'ci95': [-484.559, 319.56], 'p_bootstrap': 0.714}.

## headline (120 decisions)

- Next report at or above minimums in 70.8% of cases; median 31 min until it was issued; expected wait in the model 23.9 min.
- Forecast of the update, Brier (log-loss): agent 0.0742 (0.2702), report-to-report baseline 0.081 (0.3008), persistence 0.0833 (0.5766). Agent minus baseline Brier: -0.0070 [-0.012, -0.001].
- Reliability (agent): 0.0-0.2: p 0.099 vs 0.0 (n 21); 0.2-0.4: p 0.291 vs 0.3 (n 10); 0.8-1.0: p 0.946 vs 0.92 (n 87)
- VPI of the update > $1 in 29 decisions (mean $2505.0); mean cost of waiting $4187.0.
- Choices: {'PROCEED': 87, 'REROUTE': 17, 'WAIT': 13, 'WAIT_FOR_UPDATE': 3}; the myopic rule VPI > cost picks waiting in 0.
- The model prefers holding for the update (WAIT or WAIT_FOR_UPDATE) in 16 decisions. Predicted vs realized gain of holding (cost of the best immediate action minus cost of holding for the update): -20,000 to -5,000: -6,919 vs -20,560 (n 57); -5,000 to 0: -3,564 vs -18,298 (n 47); 0 to inf: 2,683 vs 1,848 (n 16)
- Realized gain of holding for the update, when chosen: {'mean': 1848.083, 'ci95': [-5048.077, 7495.654], 'p_bootstrap': 0.6204}; when not chosen: {'mean': -19537.633, 'ci95': [-23323.357, -15013.841], 'p_bootstrap': 0.0}.
- Following the update analysis at the first decision, minus the full agent: {'mean': 458.288, 'ci95': [-187.74, 1707.43], 'p_bootstrap': 0.3824}.
