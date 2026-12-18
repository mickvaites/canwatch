grammar Silverado;

// State grammar for Chevrolet Silverado, learned from attack-free traffic with no labels.
// States found by message rates; one token per 1-second window.
// Numbers in comments are counts from the training captures: ANTLR4 cannot hold probabilities,
// so the stochastic part of the grammar is kept here for reference only.

trip : ( cycle_b | cycle_c ) EOF ;   // start: CYCLE_B 1/2, CYCLE_C 1/2
resume : ( cycle_a | cycle_b | cycle_c | cycle_d ) EOF ;   // restart point after an illegal transition

// CYCLE_A: 97 IDs, 2570 frames/s
cycle_a : CYCLE_A+ ( cycle_b )? ;   // -> CYCLE_B 75/75

// CYCLE_B: 97 IDs, 2571 frames/s
cycle_b : CYCLE_B+ ( cycle_a | cycle_c | cycle_d )? ;   // -> CYCLE_A 74/374, -> CYCLE_C 238/374, -> CYCLE_D 62/374

// CYCLE_C: 96 IDs, 2569 frames/s
cycle_c : CYCLE_C+ ( cycle_a | cycle_b )? ;   // -> CYCLE_A 1/239, -> CYCLE_B 238/239

// CYCLE_D: 96 IDs, 2570 frames/s
cycle_d : CYCLE_D+ ( cycle_b )? ;   // -> CYCLE_B 60/60

CYCLE_A : 'CYCLE_A' ;
CYCLE_B : 'CYCLE_B' ;
CYCLE_C : 'CYCLE_C' ;
CYCLE_D : 'CYCLE_D' ;
WS : [ \t\r\n]+ -> skip ;
