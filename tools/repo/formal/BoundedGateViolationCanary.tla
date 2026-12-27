---- MODULE BoundedGateViolationCanary ----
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

BuggyRevoke ==
    /\ phase = "active"
    /\ rev < MaxRev
    /\ phase' = "revoked"
    /\ rev' = rev + 1
    /\ authorized' = TRUE

Done ==
    /\ (phase = "revoked" \/ rev = MaxRev)
    /\ UNCHANGED vars

Next == Grant \/ BuggyRevoke \/ Done

AuthRequiresActive ==
    authorized => phase = "active"
====
