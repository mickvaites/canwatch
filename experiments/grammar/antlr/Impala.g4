grammar Impala;

// State grammar for Chevrolet Impala, learned from attack-free traffic with no labels.
// States found by message rates; one token per 1-second window.
// Numbers in comments are counts from the training captures: ANTLR4 cannot hold probabilities,
// so the stochastic part of the grammar is kept here for reference only.

trip : ( cycle_a ) EOF ;   // start: CYCLE_A 2/2
resume : ( cycle_a | cycle_b ) EOF ;   // restart point after an illegal transition

// CYCLE_A: 51 IDs, 1448 frames/s
cycle_a : CYCLE_A+ ( cycle_b )? ;   // -> CYCLE_B 299/299

// CYCLE_B: 50 IDs, 1447 frames/s
cycle_b : CYCLE_B+ ( cycle_a )? ;   // -> CYCLE_A 298/298

CYCLE_A : 'CYCLE_A' ;
CYCLE_B : 'CYCLE_B' ;
WS : [ \t\r\n]+ -> skip ;
