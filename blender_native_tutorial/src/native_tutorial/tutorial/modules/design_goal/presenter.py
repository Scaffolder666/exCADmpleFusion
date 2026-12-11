"""Decision and rationale view models."""
from .content import chapter_content
from .visuals import emphasize_feature


def present(lesson, operation_index):
    chapter = chapter_content(lesson, operation_index)
    if not chapter:
        return None
    visual = emphasize_feature(chapter['title'], chapter['reasoning'])
    return {'id': chapter['id'], 'title': chapter['title'],
            'reasoning': chapter['reasoning'], 'operation_range': (chapter['start'], chapter['end']),
            'source': chapter['source'], 'alternatives': chapter['alternatives'],
            **visual}


def turn_context(lesson, first, last):
    """Step-specific rationale and its authored visual for a completed turn."""
    steps=lesson.get('steps',[])[first:last+1]
    if not steps:return None
    step=next((s for s in steps if s.get('teaching',{}).get('emphasis')=='key'),steps[-1])
    why=str(step.get('why') or '').strip()
    if not why:return None
    result={'step_id':step.get('id',''),'reasoning':why}
    for decision in lesson.get('decisions',[]):
        for beat in decision.get('script',[]):
            if beat.get('step_id')==step.get('id') and beat.get('phase')=='WHY' and beat.get('image'):
                result.update(image=beat['image'],caption=beat.get('image_caption',''))
                return result
    return result
