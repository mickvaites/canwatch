# Re-run of the thesis experiments (18 Dec 2026)


Code (Python 3, numpy, pandas):
- canlib.py: v1 (proportion divergence), v2 (per-ID rate), V2Two (two-sided variant)
- loaders.py: ROAD .log and can-train-and-test .csv readers, cached in ~/work/cache (set CAN_CACHE to change)
- run_road.py: Chapter 5 re-run plus all other ROAD normal captures. ROAD_DIR=~/Downloads/road python3 run_road.py 0.01
- run_ctt.py: Chapter 6 re-run plus the 70 unused attack captures. CTT_DIR=~/Downloads/24805533/cantrainandtest/can-train-and-test python3 run_ctt.py 0.01
- run_ext.py: SynCAN and GEM-CAN (set SYNCAN_DIR, GEMCAN_DIR; these datasets are not in Downloads)
- two_sided.py: the two-sided variant on ROAD and can-train-and-test

The last argument is the false-alarm budget (0.01 = thesis setting, 0.001 = stricter).
results/ holds the per-capture outputs from the run on 18 Dec (results_syncan_gemcan.csv covers the two new datasets).
