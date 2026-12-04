# Numbers used in Section 6, with provenance

### Frontier anchors (frontier_table.csv, D_dur / min_cell=500 / winsor=20)

### workload $w$
- `|alphabet| (filtered)` = 6
- `eps_habit` = 0.91583
- `habit MAP accuracy` = 0.5689
- `habit capacity overflow` = 0.00000
- `eps at uniform` = 0.44887
- `eps at utility optimum` = 1.29724
- `time ratio at utility optimum` = 0.8881
- `eps_min (beta=0.002)` = 0.03091
- `time ratio at eps_min` = 1.4192
- `overflow_vs_habit at eps_min` = 0.12595
- `implementable at eps_min` = False
- `slope deps/dr near r=1.02` = -2.5897
- `slope bracket r` = ('0.9660', '1.0535')
- `implementable r window` = (0.8907, 1.1393)
- `implementable eps window` = (0.29942, 1.01962)
- `implementable points` = 8/18

### owner $u$
- `|alphabet| (filtered)` = 111
- `eps_habit` = 0.81366
- `habit MAP accuracy` = 0.3027
- `habit capacity overflow` = 0.00000
- `eps at uniform` = 0.62481
- `eps at utility optimum` = 1.58540
- `time ratio at utility optimum` = 0.7322
- `eps_min (beta=0.002)` = 0.37828
- `time ratio at eps_min` = 1.3538
- `overflow_vs_habit at eps_min` = 0.05260
- `implementable at eps_min` = False
- `slope deps/dr near r=1.02` = -0.6093
- `slope bracket r` = ('0.9663', '1.0252')
- `implementable r window` = (0.7322, 1.0252)
- `implementable eps window` = (0.43422, 1.5273)
- `implementable points` = 13/20

### group $g$
- `|alphabet| (filtered)` = 158
- `eps_habit` = 1.01309
- `habit MAP accuracy` = 0.0643
- `habit capacity overflow` = 0.43334
- `eps at uniform` = 0.35984
- `eps at utility optimum` = 1.85342
- `time ratio at utility optimum` = 0.8563
- `eps_min (beta=0.002)` = 0.02558
- `time ratio at eps_min` = 1.0960
- `overflow_vs_habit at eps_min` = 0.03154
- `implementable at eps_min` = False
- `slope deps/dr near r=1.02` = -0.3843
- `slope bracket r` = ('1.0137', '1.0220')
- `implementable r window` = (0.8565, 0.967)
- `implementable eps window` = (0.15468, 1.6854)
- `implementable points` = 7/20

### Held-out agreement, tier R1, 33 designed policy points (adversary_table.csv)

### workload $w$
- `rows` = 11
- `max |eps_net - eps_theory_phat| (bits)` = 0.0003

### owner $u$
- `rows` = 11
- `max |eps_net - eps_theory_phat| (bits)` = 0.0004

### group $g$
- `rows` = 11
- `max |eps_net - eps_theory_phat| (bits)` = 0.0022

### Side-information ladder R1<R2<R3 (per source x policy point)
- `eps_theory` = 72 pairs, 0 violations
- `eps_theory_phat` = 72 pairs, 0 violations
- `eps_net` = 72 pairs, 0 violations

### Fine layer (R4 = machine id), habit policy

### workload $w$
- `n_cells` = 1810
- `eps_theory` = 0.6587
- `eps_net` = 0.6802
- `measured null floor` = -0.0123
- `held-out accuracy` = 0.5908
- `chance` = 0.3477
- `accuracy lift` = 1.699
- `H(X) bits` = 1.9662

### owner $u$
- `n_cells` = 1810
- `eps_theory` = 0.7422
- `eps_net` = 0.8321
- `measured null floor` = -0.0543
- `held-out accuracy` = 0.3118
- `chance` = 0.1613
- `accuracy lift` = 1.933
- `H(X) bits` = 5.0741

### group $g$
- `n_cells` = 1810
- `eps_theory` = 0.2787
- `eps_net` = -0.0469
- `measured null floor` = -0.2423
- `held-out accuracy` = 0.0389
- `chance` = 0.0363
- `accuracy lift` = 1.073
- `H(X) bits` = 6.9554

### Channel attack, habit policy, all tiers

### workload $w$ R1 [card type] cells=5
- `eps_theory` = 0.6587
- `eps_net` = 0.6535
- `null floor` = -0.0
- `chance` = 0.3477
- `acc_mean` = 0.5935
- `lift` = 1.707
- `eps_net/H(X)` = 0.3324

### workload $w$ R2 [card type + request size] cells=20
- `eps_theory` = 0.6587
- `eps_net` = 0.6574
- `null floor` = -0.0001
- `chance` = 0.3477
- `acc_mean` = 0.5943
- `lift` = 1.709
- `eps_net/H(X)` = 0.3344

### workload $w$ R3 [card type + request size + arrival hour] cells=480
- `eps_theory` = 0.6587
- `eps_net` = 0.7923
- `null floor` = -0.0011
- `chance` = 0.3477
- `acc_mean` = 0.6382
- `lift` = 1.835
- `eps_net/H(X)` = 0.403

### workload $w$ R4 [machine id (fine layer)] cells=1810
- `eps_theory` = 0.6587
- `eps_net` = 0.6802
- `null floor` = -0.0123
- `chance` = 0.3477
- `acc_mean` = 0.5908
- `lift` = 1.699
- `eps_net/H(X)` = 0.3459

### workload $w$ R5 [card type + tenant id] cells=6600
- `eps_theory` = 0.6587
- `eps_net` = 1.3058
- `null floor` = -0.0024
- `chance` = 0.3477
- `acc_mean` = 0.7867
- `lift` = 2.263
- `eps_net/H(X)` = 0.6641

### owner $u$ R1 [card type] cells=5
- `eps_theory` = 0.7422
- `eps_net` = 0.728
- `null floor` = -0.0003
- `chance` = 0.1613
- `acc_mean` = 0.2887
- `lift` = 1.79
- `eps_net/H(X)` = 0.1435

### owner $u$ R2 [card type + request size] cells=20
- `eps_theory` = 0.7422
- `eps_net` = 0.8082
- `null floor` = -0.0005
- `chance` = 0.1613
- `acc_mean` = 0.2953
- `lift` = 1.831
- `eps_net/H(X)` = 0.1593

### owner $u$ R3 [card type + request size + arrival hour] cells=480
- `eps_theory` = 0.7422
- `eps_net` = 1.1679
- `null floor` = -0.0065
- `chance` = 0.1613
- `acc_mean` = 0.3205
- `lift` = 1.987
- `eps_net/H(X)` = 0.2302

### owner $u$ R4 [machine id (fine layer)] cells=1810
- `eps_theory` = 0.7422
- `eps_net` = 0.8321
- `null floor` = -0.0543
- `chance` = 0.1613
- `acc_mean` = 0.3118
- `lift` = 1.933
- `eps_net/H(X)` = 0.164

### group $g$ R1 [card type] cells=5
- `eps_theory` = 0.2787
- `eps_net` = 0.2366
- `null floor` = -0.0021
- `chance` = 0.0363
- `acc_mean` = 0.0518
- `lift` = 1.428
- `eps_net/H(X)` = 0.034

### group $g$ R2 [card type + request size] cells=20
- `eps_theory` = 0.2787
- `eps_net` = 0.438
- `null floor` = -0.0036
- `chance` = 0.0363
- `acc_mean` = 0.0761
- `lift` = 2.099
- `eps_net/H(X)` = 0.063

### group $g$ R3 [card type + request size + arrival hour] cells=480
- `eps_theory` = 0.2787
- `eps_net` = 2.1394
- `null floor` = -0.0394
- `chance` = 0.0363
- `acc_mean` = 0.1653
- `lift` = 4.558
- `eps_net/H(X)` = 0.3076

### group $g$ R4 [machine id (fine layer)] cells=1810
- `eps_theory` = 0.2787
- `eps_net` = -0.0469
- `null floor` = -0.2423
- `chance` = 0.0363
- `acc_mean` = 0.0389
- `lift` = 1.073
- `eps_net/H(X)` = -0.0067

### group $g$ R5 [card type + tenant id] cells=6600
- `eps_theory` = 0.2787
- `eps_net` = 3.4742
- `null floor` = -0.0291
- `chance` = 0.0363
- `acc_mean` = 0.2885
- `lift` = 7.954
- `eps_net/H(X)` = 0.4995

### Estimator floors (estimator_floors.csv)

### algo R1 alpha=0.5
- `cells` = 5/5
- `null eps` = -0.0
- `sd` = 0.0
- `n_scored` = 889262

### algo R2 alpha=0.5
- `cells` = 10/20
- `null eps` = -0.0001
- `sd` = 0.0
- `n_scored` = 889262

### algo R3 alpha=0.5
- `cells` = 141/480
- `null eps` = -0.0011
- `sd` = 0.0001
- `n_scored` = 889262

### algo R4 alpha=0.5
- `cells` = 1709/1810
- `null eps` = -0.0123
- `sd` = 0.0003
- `n_scored` = 889262

### algo R5 alpha=0.5
- `cells` = 537/6600
- `null eps` = -0.0024
- `sd` = 0.0001
- `n_scored` = 889262

### tenant R1 alpha=0.5
- `cells` = 5/5
- `null eps` = -0.0003
- `sd` = 0.0
- `n_scored` = 3640162

### tenant R2 alpha=0.5
- `cells` = 11/20
- `null eps` = -0.0005
- `sd` = 0.0
- `n_scored` = 3640162

### tenant R3 alpha=0.5
- `cells` = 200/480
- `null eps` = -0.0065
- `sd` = 0.0
- `n_scored` = 3640162

### tenant R4 alpha=0.5
- `cells` = 1761/1810
- `null eps` = -0.0543
- `sd` = 0.0003
- `n_scored` = 3640162

### datagroup R1 alpha=0.5
- `cells` = 5/5
- `null eps` = -0.0021
- `sd` = 0.0002
- `n_scored` = 591585

### datagroup R2 alpha=0.5
- `cells` = 9/20
- `null eps` = -0.0036
- `sd` = 0.0001
- `n_scored` = 591585

### datagroup R3 alpha=0.5
- `cells` = 143/480
- `null eps` = -0.0394
- `sd` = 0.0005
- `n_scored` = 591585

### datagroup R4 alpha=0.5
- `cells` = 1680/1810
- `null eps` = -0.2423
- `sd` = 0.0006
- `n_scored` = 591585

### datagroup R5 alpha=0.5
- `cells` = 100/6600
- `null eps` = -0.0291
- `sd` = 0.0003
- `n_scored` = 591585

### Feasible-set spectrum (spectrum.json, decision_arr / n_F_dyn)

### GPU decisions
- `n` = 1036923
- `Pr[|F|=1] (pct)` = 0.0
- `Pr[|F|=0] (pct)` = 0.0163
- `Pr[|F|<=4] (pct)` = 0.0178
- `median |F|` = 273.0
- `mean |F|` = 292.48
- `p90/p99/max |F|` = (414.0, 654.0, 798.0)
- `obs in F (pct)` = 92.742
- `multi-machine tasks (pct)` = 13.939

### Coarse/fine channel facts (coarse.json)

### H_T_bits
- `H_T_bits` = 1.5819

### H_T_given_U_bits
- `H_T_given_U_bits` = 0.6937

### I(A;T)_bits
- `I(A;T)_bits` = 0.6566

### I(U;T)_bits
- `I(U;T)_bits` = 0.8882

### I(D;T)_bits
- `I(D;T)_bits` = 1.2288

### I(A;T|U)_bits
- `I(A;T|U)_bits` = 0.0183

### I(D;T|U)_bits
- `I(D;T|U)_bits` = 0.3391

### H_A_bits
- `H_A_bits` = 2.0531

### H_U_bits
- `H_U_bits` = 6.3737

### Coarse support size by cell (frac_eq_1 = type fully determined)

### coarse_support_per_user
- `cells` = 1320
- `frac_eq_1` = 0.2924
- `frac_eq_1 weighted` = 0.0379
- `frac_ge_4` = 0.378
- `log2 support weighted` = 1.7001

### coarse_support_per_workload
- `cells` = 9
- `frac_eq_1` = 0.1111
- `frac_eq_1 weighted` = 0.0121
- `frac_ge_4` = 0.7778
- `log2 support weighted` = 2.1074

### coarse_support_per_group
- `cells` = 279701
- `frac_eq_1` = 0.9454
- `frac_eq_1 weighted` = 0.584
- `frac_ge_4` = 0.0066
- `log2 support weighted` = 0.6242

### coarse_support_per_user_workload
- `cells` = 265
- `frac_eq_1` = 0.4
- `frac_eq_1 weighted` = 0.0419
- `frac_ge_4` = 0.2717
- `log2 support weighted` = 1.3593

### Held-out prediction of card type (coarse_heldout)

### T_from_nothing
- `cells` = 1
- `acc_heldout` = 0.5703
- `acc_baseline` = 0.5703
- `excess_log2` = 0.0

### T_from_U
- `cells` = 1280
- `acc_heldout` = 0.8236
- `acc_baseline` = 0.5703
- `excess_log2` = 0.5302

### T_from_D
- `cells` = 181814
- `acc_heldout` = 0.8429
- `acc_baseline` = 0.5703
- `excess_log2` = 0.5638

### T_from_U_A
- `cells` = 249
- `acc_heldout` = 0.892
- `acc_baseline` = 0.5477
- `excess_log2` = 0.7038

### M_from_D_T
- `cells` = 195451
- `acc_heldout` = 0.0055
- `acc_baseline` = 0.0049
- `excess_log2` = 0.1739

### No-information baselines (coarse.json.baseline_no_information)

### mode_T
- `mode_T` = MISC

### acc_T_on_test
- `acc_T_on_test` = 0.5703

### acc_M_on_test_global_mode
- `acc_M_on_test_global_mode` = 0.0049

### acc_M_on_test_given_T
- `acc_M_on_test_given_T` = 0.0082

### mean_log2_machines_within_type
- `mean_log2_machines_within_type` = 8.4972

### Fine-layer held-out MI lower bounds (heldout.json.heldout_mi)

### I(M;A|U)
- `H_M|C bits` = 8.7391
- `heldout CE bits` = 8.8965
- `I lower bound bits` = 0.0
- `test coverage of train support` = 0.95

### I(M;D|U)
- `H_M|C bits` = 8.5981
- `heldout CE bits` = 7.9178
- `I lower bound bits` = 0.6803
- `test coverage of train support` = 0.3184

### I(M;T|U)
- `H_M|C bits` = 8.5985
- `heldout CE bits` = 8.1723
- `I lower bound bits` = 0.4262
- `test coverage of train support` = 0.9482

### I(M;R|U)
- `H_M|C bits` = 8.5985
- `heldout CE bits` = 8.6906
- `I lower bound bits` = 0.0
- `test coverage of train support` = 0.9242

### I(M;A|U,T)
- `H_M|C bits` = 8.2622
- `heldout CE bits` = 8.4914
- `I lower bound bits` = 0.0
- `test coverage of train support` = 0.95

### Fine-layer mode accuracy (heldout.json)

### U
- `strata` = 1320
- `modal_acc_pooled` = 0.0117
- `frac support==1` = 0.0568
- `test placements` = 2308501

### UA
- `strata` = 265
- `modal_acc_pooled` = 0.0051
- `frac support==1` = 0.0755
- `test placements` = 452035

### D
- `strata` = 279701
- `modal_acc_pooled` = 0.005
- `frac support==1` = 0.3925
- `test placements` = 2304665

### DT
- `strata` = 301486
- `modal_acc_pooled` = 0.0055
- `frac support==1` = 0.3941
- `test placements` = 2304665

### R
- `strata` = 6
- `modal_acc_pooled` = 0.0086
- `frac support==1` = 0.0
- `test placements` = 2308501

### Declared card type (coarse.json.declared_type)

### declared_type
- `placement pct` = 1.7376
- `agreement spec vs observed pct` = 100.0

### Trace scale / quality (quality.json)

### tasks
- `rows` = 1261050
- `gpu task pct` = 82.24
- `frac plan_gpu<=1` = 0.9707371823304574
- `delay p50/p90/p99 s` = {'0.5': 0.0, '0.9': 3.0, '0.99': 41.0}

### instances
- `rows` = 7190945
- `usable` = 4615959
- `gpu instances` = 4615958

### cluster
- `packing rate` = 0.3478
- `distinct machines seen by gpu` = 1810
- `machines by type` = {'P100': 798, 'T4': 497, 'MISC': 280, 'V100M32': 135, 'V100': 104, 'CPU': 83}

### assets
- `unique users` = 1433
- `unique task names` = 1055501
- `group_unique` = 316956
- `workload values` = {'bert': 54887, 'ctr': 27083, 'nmt': 10363, 'inception': 5440, 'graphlearn': 3754, 'resnet': 541, 'xlnet': 415, 'rl': 249, 'vgg': 66}

### Dataset (acd_dataset_summary.json)
- `total_rows` = 1261050
- `A` = 24
- `C` = 6
- `D` = 1433
- `R_size` = 136090
- `whitelist_size` = 2
- `projection_product_beta` = 206352
- `alpha_size` = 164820
- `independent_gap` = 70262
- `pairwise_gap` = 28730
- `nondecomposable` = True
- `authorized_placements` = 1048065
- `unauthorized_placements` = 212985
- `train_rows` = 882735
- `test_rows` = 378315
- `threshold` = 4
- `policy` = sensitivity(d) + privacy_level(a) + trust_level(c) >= 4
- `elapsed_sec` = 26.9

### JTA main table (main_table_result.json)

### none
- `detection_rate` = 0.0
- `false_reject_rate` = 0.0
- `fn_violation_missed` = 212985
- `fp_authorized_rejected` = 0
- `precision` = 0.0
- `tn_authorized_accepted` = 1048065
- `tp_violation_caught` = 0

### independent
- `detection_rate` = 0.0
- `false_reject_rate` = 0.0
- `fn_violation_missed` = 212985
- `fp_authorized_rejected` = 0
- `precision` = 0.0
- `tn_authorized_accepted` = 1048065
- `tp_violation_caught` = 0

### pairwise
- `detection_rate` = 0.888199
- `false_reject_rate` = 0.0
- `fn_violation_missed` = 23812
- `fp_authorized_rejected` = 0
- `precision` = 1.0
- `tn_authorized_accepted` = 1048065
- `tp_violation_caught` = 189173

### label
- `detection_rate` = 0.055051
- `false_reject_rate` = 0.305841
- `fn_violation_missed` = 201260
- `fp_authorized_rejected` = 320541
- `precision` = 0.035288
- `tn_authorized_accepted` = 727524
- `tp_violation_caught` = 11725

### joint
- `detection_rate` = 1.0
- `false_reject_rate` = 0.0
- `fn_violation_missed` = 0
- `fp_authorized_rejected` = 0
- `precision` = 1.0
- `tn_authorized_accepted` = 1048065
- `tp_violation_caught` = 212985

### JA-BPRP main table, full-data point estimates (point2_main_result.json)

### real_placement
- `cmi_bits` = 1.763146
- `map_accuracy` = 0.004754
- `max_pair_tv` = 1.0

### deterministic
- `cmi_bits` = 1.837477
- `map_accuracy` = 0.006242
- `max_pair_tv` = 1.0

### URFS_uniform
- `cmi_bits` = 1.144831
- `map_accuracy` = 0.00218
- `max_pair_tv` = 1.0

### common_cost
- `cmi_bits` = 1.144831
- `map_accuracy` = 0.013079
- `max_pair_tv` = 1.0

### JA_BPRP
- `cmi_bits` = 1.085449
- `map_accuracy` = 0.002941
- `max_pair_tv` = 1.0

### TCEB matrix, accept counts (point3_main_result.json)

### TCEB
- `expired` = 1261050/1261050 rejected
- `overcommit` = 1261050/1261050 rejected
- `replay` = 1261050/1261050 rejected
- `short_interval` = 1261050/1261050 rejected
- `tampered` = 1261050/1261050 rejected
- `valid` = 0/1261050 rejected
- `wrong_task` = 1261050/1261050 rejected

### RATS
- `expired` = 1261050/1261050 rejected
- `overcommit` = 0/1261050 rejected
- `replay` = 0/1261050 rejected
- `short_interval` = 0/1261050 rejected
- `tampered` = 1261050/1261050 rejected
- `valid` = 0/1261050 rejected
- `wrong_task` = 0/1261050 rejected

### RATS_no_epoch
- `expired` = 1261050/1261050 rejected
- `overcommit` = 0/1261050 rejected
- `replay` = 0/1261050 rejected
- `short_interval` = 0/1261050 rejected
- `tampered` = 1261050/1261050 rejected
- `valid` = 0/1261050 rejected
- `wrong_task` = 0/1261050 rejected

### Static
- `expired` = 0/1261050 rejected
- `overcommit` = 0/1261050 rejected
- `replay` = 0/1261050 rejected
- `short_interval` = 1261050/1261050 rejected
- `tampered` = 1261050/1261050 rejected
- `valid` = 0/1261050 rejected
- `wrong_task` = 0/1261050 rejected

### ERDB matrix, reject counts (point4_main_result.json)

### ERDB
- `incomplete` = 461596
- `replay` = 461596
- `tamper` = 461596
- `valid` = 0
- `wrong_compute` = 461596

### FinalHash
- `incomplete` = 461596
- `replay` = 0
- `tamper` = 0
- `valid` = 0
- `wrong_compute` = 0

### MerkleRoot
- `incomplete` = 461596
- `replay` = 0
- `tamper` = 0
- `valid` = 0
- `wrong_compute` = 0

### InToto
- `incomplete` = 461596
- `replay` = 461596
- `tamper` = 0
- `valid` = 0
- `wrong_compute` = 0

### Overhead (security_experiments.json.overhead)
- `hash_chain_per_op_us` = 11.41
- `hash_chain_sec` = 1.1407
- `hmac_per_op_us` = 13.47
- `hmac_verify_sec` = 1.3472
- `independent_per_op_us` = 0.11
- `independent_sec` = 0.1446
- `jta_lookup_sec` = 0.205
- `jta_per_op_us` = 0.16
- `operations` = 1261050
- `pairwise_per_op_us` = 0.2
- `pairwise_sec` = 0.2574

### Threshold sensitivity (security_experiments.json.sensitivity)

### tau=0
- `R_size_est` = 1048065
- `tp` = 0
- `fn` = 212985
- `fp` = 0
- `detection` = 0.0
- `false reject` = 0.0

### tau=1
- `R_size_est` = 1048065
- `tp` = 0
- `fn` = 212985
- `fp` = 0
- `detection` = 0.0
- `false reject` = 0.0

### tau=2
- `R_size_est` = 1049780
- `tp` = 1715
- `fn` = 211270
- `fp` = 0
- `detection` = 0.0081
- `false reject` = 0.0

### tau=3
- `R_size_est` = 1073285
- `tp` = 25220
- `fn` = 187765
- `fp` = 0
- `detection` = 0.1184
- `false reject` = 0.0

### tau=4
- `R_size_est` = 1261050
- `tp` = 212985
- `fn` = 0
- `fp` = 0
- `detection` = 1.0
- `false reject` = 0.0

### tau=5
- `R_size_est` = 1135061
- `tp` = 212985
- `fn` = 0
- `fp` = 125989
- `detection` = 1.0
- `false reject` = 0.1202

### tau=6
- `R_size_est` = 576710
- `tp` = 212985
- `fn` = 0
- `fp` = 684340
- `detection` = 1.0
- `false reject` = 0.653

### tau=7
- `R_size_est` = 322054
- `tp` = 212985
- `fn` = 0
- `fp` = 938996
- `detection` = 1.0
- `false reject` = 0.8959

### Placement scalability (security_experiments.json.scalability)

### n=126105
- `lookup s` = 0.0195
- `per op us` = 0.1546
- `projection s` = 0.0926
- `|beta|` = 206352
- `|R|` = 136090

### n=315262
- `lookup s` = 0.0481
- `per op us` = 0.1526
- `projection s` = 0.0907
- `|beta|` = 206352
- `|R|` = 136090

### n=630525
- `lookup s` = 0.0946
- `per op us` = 0.15
- `projection s` = 0.0942
- `|beta|` = 206352
- `|R|` = 136090

### n=945787
- `lookup s` = 0.1412
- `per op us` = 0.1493
- `projection s` = 0.1127
- `|beta|` = 206352
- `|R|` = 136090

### n=1261050
- `lookup s` = 0.1905
- `per op us` = 0.1511
- `projection s` = 0.1185
- `|beta|` = 206352
- `|R|` = 136090

### Asset scalability (strengthened_experiments.json.Q8)

### A=10 C=4 D=100
- `|R|` = 1182
- `|beta|` = 4000
- `projection s` = 0.0002
- `per op us` = 0.12

### A=24 C=6 D=1433
- `|R|` = 61882
- `|beta|` = 206352
- `projection s` = 0.0195
- `per op us` = 0.19

### A=50 C=10 D=5000
- `|R|` = 750530
- `|beta|` = 2500000
- `projection s` = 0.3926
- `per op us` = 0.27

### Attacks (security_experiments.json.attacks / strengthened Q10)

### random_unauthorized
- `attempts` = 3388
- `detected` = 3388
- `rate` = 1.0

### targeted_field_swap
- `attempts` = 0
- `detected` = 0
- `rate` = 0.0

### decomposition_exploit
- `attempts` = 10000
- `detected` = 10000
- `rate` = 1.0

### random
- `attempts` = 3388
- `detected` = 3388
- `rate` = 1.0

### adaptive_independent_bypass
- `attempts` = 5000
- `detected` = 5000
- `rate` = 1.0

### adaptive_pairwise_bypass
- `attempts` = 5000
- `detected` = 5000
- `rate` = 1.0

### adaptive_field_flip
- `attempts` = 0
- `detected` = 0
- `rate` = 0.0

### Bootstrap CMI (strengthened_experiments.json.Q4)
- `JA_BPRP` = {'mean': 1.128554, 'ci95_low': 1.098944, 'ci95_high': 1.148342}
- `URFS` = {'mean': 1.21703, 'ci95_low': 1.194321, 'ci95_high': 1.240132}
- `JA_BPRP_vs_URFS_diff` = {'mean': -0.088476, 'ci95_low': -0.100157, 'ci95_high': -0.075949}
- `ja_better_count` = 50
- `n_bootstrap` = 50
- `sign_test_p_value` = 0.0
- `significant_at_005` = True

### Wilcoxon (strengthened_experiments.json.Q12)
- `jta_better_count` = 200
- `jta_mean_detection` = 1.0
- `mean_difference` = 0.1116
- `n_samples` = 200
- `p_value` = 0.0
- `pairwise_mean_detection` = 0.8884
- `significant_at_005` = True
- `test` = Wilcoxon signed-rank (bootstrap)

### Ablation (ablation_study.json)

### jta_ablation.JTA_full
- `detection_rate` = 1.0
- `false_reject_rate` = 0.0
- `fn` = 0
- `fp` = 0
- `tn` = 1048065
- `tp` = 212985

### jta_ablation.JTA_no_gap_detection
- `detection_rate` = 1.0
- `false_reject_rate` = 0.0
- `fn` = 0
- `fp` = 0
- `tn` = 1048065
- `tp` = 212985

### jta_ablation.JTA_no_candidate_filter
- `detection_rate` = 0.0
- `false_reject_rate` = 0.0
- `fn` = 212985
- `fp` = 0
- `tn` = 1048065
- `tp` = 0

### jta_ablation.JTA_independent_only
- `detection_rate` = 0.0
- `false_reject_rate` = 0.0
- `fn` = 212985
- `fp` = 0
- `tn` = 1048065
- `tp` = 0

### jta_ablation.JTA_pairwise_only
- `detection_rate` = 0.8882
- `false_reject_rate` = 0.0
- `fn` = 23812
- `fp` = 0
- `tn` = 1048065
- `tp` = 189173

### jabrp_ablation.JA_BPRP_full
- `cmi_bits` = 1.085449

### jabrp_ablation.JA_BPRP_no_auth_filter
- `cmi_bits` = 1.144831

### jabrp_ablation.JA_BPRP_no_randomization
- `cmi_bits` = 1.837477

### jabrp_ablation.JA_BPRP_no_privacy_opt
- `cmi_bits` = 1.144831

### tceb_ablation.TCEB_full
- `detection_rate` = 0.8333
- `expired` = 0
- `overcommit` = 0
- `replay` = 1000
- `short_interval` = 0
- `tampered` = 0
- `valid` = 1000
- `valid_accept_rate` = 1.0
- `wrong_task` = 0

### tceb_ablation.TCEB_no_signature
- `detection_rate` = 0.8333
- `expired` = 0
- `overcommit` = 0
- `replay` = 1000
- `short_interval` = 0
- `tampered` = 0
- `valid` = 1000
- `valid_accept_rate` = 1.0
- `wrong_task` = 0

### tceb_ablation.TCEB_no_task_binding
- `detection_rate` = 0.6667
- `expired` = 0
- `overcommit` = 0
- `replay` = 1000
- `short_interval` = 0
- `tampered` = 0
- `valid` = 1000
- `valid_accept_rate` = 1.0
- `wrong_task` = 1000

### tceb_ablation.TCEB_no_epoch
- `detection_rate` = 0.8333
- `expired` = 0
- `overcommit` = 0
- `replay` = 1000
- `short_interval` = 0
- `tampered` = 0
- `valid` = 1000
- `valid_accept_rate` = 1.0
- `wrong_task` = 0

### tceb_ablation.TCEB_no_timestamp
- `detection_rate` = 0.6667
- `expired` = 1000
- `overcommit` = 0
- `replay` = 1000
- `short_interval` = 0
- `tampered` = 0
- `valid` = 1000
- `valid_accept_rate` = 1.0
- `wrong_task` = 0

### tceb_ablation.TCEB_no_interval
- `detection_rate` = 0.6667
- `expired` = 0
- `overcommit` = 0
- `replay` = 1000
- `short_interval` = 1000
- `tampered` = 0
- `valid` = 1000
- `valid_accept_rate` = 1.0
- `wrong_task` = 0

### tceb_ablation.TCEB_no_capacity
- `detection_rate` = 0.5
- `expired` = 0
- `overcommit` = 1000
- `replay` = 1000
- `short_interval` = 0
- `tampered` = 1000
- `valid` = 1000
- `valid_accept_rate` = 1.0
- `wrong_task` = 0

### erdb_ablation.ERDB_full
- `detection_rate` = 1.0
- `incomplete` = 0
- `replay` = 0
- `tamper` = 0
- `valid` = 1000
- `valid_accept_rate` = 1.0
- `wrong_compute` = 0

### erdb_ablation.ERDB_no_signature
- `detection_rate` = 1.0
- `incomplete` = 0
- `replay` = 0
- `tamper` = 0
- `valid` = 1000
- `valid_accept_rate` = 1.0
- `wrong_compute` = 0

### erdb_ablation.ERDB_no_chain
- `detection_rate` = 1.0
- `incomplete` = 0
- `replay` = 0
- `tamper` = 0
- `valid` = 1000
- `valid_accept_rate` = 1.0
- `wrong_compute` = 0

### erdb_ablation.ERDB_no_compute
- `detection_rate` = 1.0
- `incomplete` = 0
- `replay` = 0
- `tamper` = 0
- `valid` = 1000
- `valid_accept_rate` = 1.0
- `wrong_compute` = 0

### erdb_ablation.ERDB_no_order
- `detection_rate` = 1.0
- `incomplete` = 0
- `replay` = 0
- `tamper` = 0
- `valid` = 1000
- `valid_accept_rate` = 1.0
- `wrong_compute` = 0

### erdb_ablation.ERDB_no_completeness
- `detection_rate` = 0.75
- `incomplete` = 1000
- `replay` = 0
- `tamper` = 0
- `valid` = 1000
- `valid_accept_rate` = 1.0
- `wrong_compute` = 0

### Published baselines (published_baselines_result.json)

### point1.OPA_policy_rules
- `detection_rate` = 1.0
- `false_reject_rate` = 0.0
- `fn` = 0
- `fp` = 0
- `tn` = 1048065
- `tp` = 212985

### point1.JTA_lookup
- `detection_rate` = 1.0
- `false_reject_rate` = 0.0
- `fn` = 0
- `fp` = 0
- `tn` = 1048065
- `tp` = 212985

### point2.Chen_2025
- `cmi_bits` = 1.144831
- `map_accuracy` = 0.013079

### point2.JA_BPRP
- `cmi_bits` = 1.085449
- `map_accuracy` = 0.002941

### point2.URFS
- `cmi_bits` = 1.144831
- `map_accuracy` = 0.00218

### point3.FL_TEE_attestation
- `expired` = 1261050rej/0acc
- `overcommit` = 0rej/1261050acc
- `replay` = 0rej/1261050acc
- `short_interval` = 0rej/1261050acc
- `tampered` = 0rej/1261050acc
- `valid` = 0rej/1261050acc
- `wrong_task` = 1261050rej/0acc

### point3.RATS_EAT
- `expired` = 1261050rej/0acc
- `overcommit` = 0rej/1261050acc
- `replay` = 0rej/1261050acc
- `short_interval` = 0rej/1261050acc
- `tampered` = 0rej/1261050acc
- `valid` = 0rej/1261050acc
- `wrong_task` = 0rej/1261050acc

### point3.Static
- `expired` = 0rej/1261050acc
- `overcommit` = 0rej/1261050acc
- `replay` = 0rej/1261050acc
- `short_interval` = 0rej/1261050acc
- `tampered` = 0rej/1261050acc
- `valid` = 0rej/1261050acc
- `wrong_task` = 0rej/1261050acc

### point4.SmartContract_2024
- `incomplete` = 461596rej/0acc
- `replay` = 461596rej/0acc
- `tamper` = 461596rej/0acc
- `valid` = 0rej/461596acc
- `wrong_compute` = 0rej/461596acc

### point4.ERDB
- `incomplete` = 461596rej/0acc
- `replay` = 461596rej/0acc
- `tamper` = 461596rej/0acc
- `valid` = 0rej/461596acc
- `wrong_compute` = 461596rej/0acc

### point4.InToto
- `incomplete` = 0rej/461596acc
- `replay` = 461596rej/0acc
- `tamper` = 0rej/461596acc
- `valid` = 0rej/461596acc
- `wrong_compute` = 0rej/461596acc

### TCEB unified full-data re-run (strengthened_experiments.json.Q7)
- `detection_rate` = 1.0
- `expired` = 0
- `overcommit` = 0
- `replay` = 0
- `short_interval` = 0
- `tampered` = 0
- `valid` = 1000
- `valid_accept_rate` = 1.0
- `wrong_task` = 0
