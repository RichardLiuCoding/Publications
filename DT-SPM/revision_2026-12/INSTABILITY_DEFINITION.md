# Instability definition used for R2 (recorded 2026-12-12, before any R2 count was computed)

Primary: a condition is unstable when Q_align > 50 nm (strict). Applied unchanged to measured Q_align
(truth) and to each model's held-out prediction of Q_align in nm (label). Nothing is fitted.

Sources
- R1 clean manuscript, "Predicting measurement quality", paragraph 2: "A small subset of conditions shows
  runaway behavior, with Qalign above 50 nm ... The controls-only model identifies many of these unstable
  conditions but misses some and also produces false alarms (Fig. 6d), whereas the deterministic twin
  identifies none."
- R1 clean SI, Supplementary Note 2: "the controls-only gradient-boosted model identifies many conditions
  with Qalign above 50 nm, but misses some and also produces false alarms."

Other definitions found, not used as primary
- DT-SPM_full_digital_twin.ipynb cell 36 and the Tap300/Multi75 TRANSFER notebooks cell 35:
  'feedback_oscillation' when Q_stab exceeds its 90th percentile over experimental conditions
  (logged stab_unstable_nm = 4.351 nm, AlScN; 8.224 nm, grating). Cell 24/23: regime 'unstable' if
  Q_stab > 5 nm. These act on Q_stab, for which the R1 benchmark has no predictions, and the
  manuscript does not state either threshold.
- Q_safety has no threshold anywhere; the manuscript says it does not establish mechanical safety.
