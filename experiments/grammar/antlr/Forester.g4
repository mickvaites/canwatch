grammar Forester;

// State grammar for Subaru Forester, learned from attack-free traffic with no labels.
// States found by message rates; one token per 1-second window.
// Numbers in comments are counts from the training captures: ANTLR4 cannot hold probabilities,
// so the stochastic part of the grammar is kept here for reference only.

trip : ( accessory | running ) EOF ;   // start: ACCESSORY 1/2, RUNNING 1/2
resume : ( accessory | running ) EOF ;   // restart point after an illegal transition

// ACCESSORY: 13 IDs, 163 frames/s
accessory : ACCESSORY+ ;

// RUNNING: 50 IDs, 1614 frames/s
running : RUNNING+ ( accessory )? ;   // -> ACCESSORY 1/1

ACCESSORY : 'ACCESSORY' ;
RUNNING : 'RUNNING' ;
WS : [ \t\r\n]+ -> skip ;
