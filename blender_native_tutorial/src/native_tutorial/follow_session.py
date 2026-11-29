"""Pure state machine for a reactive, non-destructive CAD tutorial.

The expert clock is separate from learner progress. Evidence is scoped to
one practice object and one newly observed native operator. Geometry change
and operator identity are a heuristic, never proof of matching dimensions.
"""
from dataclasses import dataclass, field
from math import isfinite

def normalized(op):
    return str(op).lower().replace('_ot_', '.')

def parameter_delta(expected, observed):
    """Return signed relative deviation when both values are numeric."""
    if not isinstance(expected,(int,float)) or not isinstance(observed,(int,float)):
        return None
    if not isfinite(expected) or not isfinite(observed):return None
    return (observed-expected)/max(abs(expected),1e-9)

@dataclass
class FollowSession:
    mode: str = 'WATCH'
    index: int = -1
    waiting: bool = False
    completed: set = field(default_factory=set)
    skipped: set = field(default_factory=set)
    evidence: bool = False
    feedback: str = ''
    object_id: int = 0
    baseline: object = None
    last_operator: object = None
    pending: bool = False
    entered: float = 0.
    observed_seconds: float = 0.
    opacity: float = 1.
    callouts: bool = True

    def reset(self):
        self.index=-1
        self.waiting=False
        self.completed.clear()
        self.skipped.clear()
        self.feedback=''
        self.evidence=False
        self.pending=False

    def enter(self,index,object_id,signature,operator,now):
        self.index=index
        self.object_id=object_id
        self.baseline=signature
        self.last_operator=operator
        self.pending=False
        self.evidence=False
        self.waiting=False
        self.entered=now
        self.feedback=''

    def observe(self,object_id,signature,operator,expected,now):
        if self.mode!='FOLLOW' or self.index<0 or self.evidence:return False
        if not object_id or signature is None:
            return False
        if object_id!=self.object_id or self.baseline is None:
            self.object_id=object_id
            self.baseline=signature
            self.last_operator=operator
            self.pending=False
            return False
        if operator != self.last_operator:
            self.last_operator=operator
            self.pending=bool(operator and normalized(operator[1])==normalized(expected))
        if self.pending and signature != self.baseline:
            self.evidence=True
            self.completed.add(self.index)
            self.observed_seconds=max(0.,now-self.entered)
            self.feedback='Operation observed; dimensions not verified'
            return True
        # Unrelated edits are not evidence. Rebase so a subsequent expected
        # operator must produce its own newly observed geometry change.
        if not self.pending:
            self.baseline=signature
        return False

    def gate(self):
        self.waiting=self.mode=='FOLLOW' and not self.evidence and self.index not in self.skipped
        return self.waiting

    def bypass(self):
        self.skipped.add(self.index)
        self.waiting=False
        self.feedback='Continued without verifying the operation'

    def set_mode(self,mode):
        if mode not in ('WATCH','FOLLOW','FREEFORM'):raise ValueError(mode)
        self.mode=mode
        self.waiting=False

