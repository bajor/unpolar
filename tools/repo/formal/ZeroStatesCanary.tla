---- MODULE ZeroStatesCanary ----
VARIABLES x

Init == x = 0 /\ x = 1
Next == x' = x
Inv == TRUE
====
