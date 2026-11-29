"""Pure first-visit guidance state, independent of Blender drawing and timers."""
class Tour:
    def __init__(self,seen=()):
        self.seen=set(seen)
        self.waiting=None
        self.replay=False
    def cue(self,position,decision):
        # One purposeful stop per decision: the first tool activation.
        if position['stage']=='TOOL' and position['index']==decision['start']:
            return decision['id']+':intro'
        return None
    def check(self,position,decision):
        key=self.cue(position,decision)
        self.waiting=key if key and not self.replay and key not in self.seen else None
        return self.waiting
    def acknowledge(self):
        key=self.waiting
        if key:self.seen.add(key)
        self.waiting=None
        return key
    def clear(self):
        self.waiting=None
    def repeat(self):
        self.clear();self.replay=True
