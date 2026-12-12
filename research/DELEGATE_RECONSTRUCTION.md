# 2019 Delegate reconstruction status

## Implemented and testable
`delegate_rules.py` consumes the source-pinned, checksum-verified TSV tables produced by `extract_3k_ccp.py`.
It implements independent threshold predicates, numerical ceilings, excess melee scales, tower base KPS, and context-specific modifier selection. Values and conditions come from campaign_variables and autoresolver modifier tables; tests check exact boundaries and actual AI/ambush/siege/human records. This is NOT an original-engine run.

## Research boundary
- [Creative Assembly technical explanation of BCOP](https://www.dailymotion.com/video/xab2ypy): reduced unit-versus-unit combat simulation for AI decisions. The video concerns Warhammer, not exact 3K 2019 mechanics.
- [Developer paper](https://library.distantreader.org/stacks/journals-ojs/aiide/aiide-36830.pdf): older heuristic method calculates damage rates and estimates defeat. It does not publish the 2019 army solver.
- The 2019 snapshot has no separately named BCOP/KPS matrix file in its Git tree. CCP matrices and starting values are different quantities. Do not divide CCP by timestep or treat a delta as HP damage.
- [TK Script Extender](https://github.com/Ironictw2st/TK-ScriptExtender/blob/HEAD/crates/script_extender/src/autoresolve.rs) describes a later 1.7.2 implementation: duel chance is base + min(eligible characters per side)*character modifier - previous duels*additional modifier, clamped to min/max. The stronger candidate wins unless power difference exceeds refusal threshold. Candidate construction, original random choice and 2019 parity unknown. This is not evidence for a complete 2019 battle loop. Do not import extender's custom plan/formula overrides as vanilla.
- Unresolved: conversion from original stats/CCP to BCOP/KPS; unit selection and match order; charge and ranged time/damage; modifier combination/priority; zero-denominator handling; army strength weighting; post-battle casualty transfer and pursuit formula; original engine observations. Rule functions expose individual predicates, not their evaluation order. Exact time units unknown; use same time unit as source.
- No complete battle result is emitted. The next full solver must consume confirmed pairwise KPS and selection rules. If unavailable, obtain independent 2019 engine observations, or explicitly approve a documented approximation. No silent substitution with a new algorithm.
- Native RW implementation and multiplayer tests are separate milestones.
