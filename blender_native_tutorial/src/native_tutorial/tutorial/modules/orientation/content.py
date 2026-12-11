"""Opening narration and concise lesson overview content."""
def greeting(lesson):
    """Spoken welcome before the overview."""
    name=str(lesson.get('title') or 'model').strip().lower()
    return 'Hi everyone! Today, let’s design '+('an ' if name[:1] in 'aeiou' else 'a ')+name+'.'


def overview_text(lesson, design_decisions=None):
    intro = ('This tutorial is part of EXCAMPLE, the teaching layer inside Blender. '
             'Blender is the 3D workspace; EXCAMPLE guides the modeling steps and explains the design choices.')
    if lesson.get('overview'):return greeting(lesson)+' '+intro+' '+lesson['overview']
    description=lesson.get('description') or ('This is '+lesson.get('title','the reconstructed model')+'.')
    if design_decisions is None:
        try:
            from ..design_goal.logic import design_decisions
        except ImportError:
            design_decisions=lambda lesson: []
    goals=[d['title'].rstrip('.') for d in design_decisions(lesson)]
    return greeting(lesson)+' '+intro+' '+description+(' We will explore these design goals: '+'; '.join(goals)+'.' if goals else '')
