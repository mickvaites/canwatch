grammar Traverse;

// State grammar for Chevrolet Traverse, learned from attack-free traffic with no labels.
// States found by message rates; one token per 1-second window.
// Numbers in comments are counts from the training captures: ANTLR4 cannot hold probabilities,
// so the stochastic part of the grammar is kept here for reference only.

trip : ( normal ) EOF ;   // start: NORMAL 2/2
resume : ( normal ) EOF ;   // restart point after an illegal transition

// NORMAL: 61 IDs, 2000 frames/s
normal : NORMAL+ ;

NORMAL : 'NORMAL' ;
WS : [ \t\r\n]+ -> skip ;
