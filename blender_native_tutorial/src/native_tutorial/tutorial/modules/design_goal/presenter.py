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
