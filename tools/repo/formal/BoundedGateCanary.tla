---- MODULE BoundedGateCanary ----
EXTENDS Naturals

CONSTANT MaxRev

VARIABLES phase, rev, authorized

vars == <<phase, rev, authorized>>

Init ==
    /\ phase = "idle"
    /\ rev = 0
    /\ authorized = FALSE

Grant ==
    /\ phase = "idle"
    /\ rev < MaxRev
    /\ phase' = "active"
    /\ rev' = rev + 1
    /\ authorized' = TRUE

Revoke ==
    /\ phase = "active"
    /\ rev < MaxRev
    /\ phase' = "revoked"
    /\ rev' = rev + 1
    /\ authorized' = FALSE

Done ==
    /\ (phase = "revoked" \/ rev = MaxRev)
    /\ UNCHANGED vars

Next == Grant \/ Revoke \/ Done

TypeOK ==
    /\ phase \in {"idle", "active", "revoked"}
    /\ rev \in 0..MaxRev
    /\ authorized \in BOOLEAN

AuthRequiresActive ==
    authorized => phase = "active"
====
