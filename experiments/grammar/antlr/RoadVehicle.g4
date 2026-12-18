grammar RoadVehicle;

// State grammar for ROAD, learned from attack-free traffic with no labels.
// States found by message presence; one token per 1-second window.
// Numbers in comments are counts from the training captures: ANTLR4 cannot hold probabilities,
// so the stochastic part of the grammar is kept here for reference only.

trip : ( running | partial_52 ) EOF ;   // start: RUNNING 1/2, PARTIAL_52 1/2
resume : ( running | partial_52 | partial_98 | off | partial_83 | partial_44 | partial_25 ) EOF ;   // restart point after an illegal transition

// RUNNING: 105 IDs, 2392 frames/s, lasts 3-1648 s (median 627)
running : RUNNING+ ( partial_98 )? ;   // -> PARTIAL_98 3/3

// PARTIAL_52: 52 IDs, 797 frames/s, lasts 4-139 s (median 11)
partial_52 : PARTIAL_52+ ( running | partial_98 | partial_44 | partial_25 )? ;   // -> RUNNING 1/13, -> PARTIAL_98 2/13, -> PARTIAL_44 8/13, -> PARTIAL_25 2/13

// PARTIAL_98: 98 IDs, 2103 frames/s, lasts 1-23 s (median 3)
partial_98 : PARTIAL_98+ ( running | partial_83 )? ;   // -> RUNNING 2/5, -> PARTIAL_83 3/5

// OFF: 0 IDs, 0 frames/s, lasts 2-19 s (median 5)
off : OFF+ ( partial_52 | partial_98 )? ;   // -> PARTIAL_52 3/4, -> PARTIAL_98 1/4

// PARTIAL_83: 83 IDs, 1527 frames/s, lasts 8-27 s (median 13)
partial_83 : PARTIAL_83+ ( partial_52 )? ;   // -> PARTIAL_52 3/3

// PARTIAL_44: 44 IDs, 785 frames/s, lasts 1-16 s (median 2)
partial_44 : PARTIAL_44+ ( partial_52 | partial_25 )? ;   // -> PARTIAL_52 4/9, -> PARTIAL_25 5/9

// PARTIAL_25: 25 IDs, 230 frames/s, lasts 1-8 s (median 6)
partial_25 : PARTIAL_25+ ( partial_52 | off | partial_44 )? ;   // -> PARTIAL_52 2/7, -> OFF 4/7, -> PARTIAL_44 1/7

RUNNING : 'RUNNING' ;
PARTIAL_52 : 'PARTIAL_52' ;
PARTIAL_98 : 'PARTIAL_98' ;
OFF : 'OFF' ;
PARTIAL_83 : 'PARTIAL_83' ;
PARTIAL_44 : 'PARTIAL_44' ;
PARTIAL_25 : 'PARTIAL_25' ;
WS : [ \t\r\n]+ -> skip ;
