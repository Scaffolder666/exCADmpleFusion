"""Pure first-visit guidance state, independent of Blender drawing and timers."""
class Tour:
    def __init__(self,seen=()):
        self.seen=set(seen)
        self.waiting=None
        self.replay=False
        self.replay_decision=None
    def cue(self,position,decision,tool_active=True):
        # One purposeful stop per decision: the first tool activation.
        if position['stage']==('TOOL' if tool_active else 'SELECT') and position['index']==decision['start']:
            return decision['id']+':intro'
        return None
    def check(self,position,decision,tool_active=True):
        if self.replay_decision is not None and self.replay_decision!=decision['id']:self.replay_decision=None
        key=self.cue(position,decision,tool_active)
        self.waiting=key if key and not self.replay and self.replay_decision!=decision['id'] and key not in self.seen else None
        return self.waiting
    def acknowledge(self):
        key=self.waiting
        if key:self.seen.add(key)
        self.waiting=None
        return key
    def clear(self):
        self.waiting=None
    def repeat(self,decision_id=None):
        self.clear()
        if decision_id is None:self.replay=True
        else:self.replay_decision=decision_id
