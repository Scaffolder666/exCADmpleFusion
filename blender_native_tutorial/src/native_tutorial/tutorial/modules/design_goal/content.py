"""Authored decision language and valid alternatives for a tutorial chapter."""


def chapter_content(lesson, operation_index):
    """Return the decision connected to an operation, including provenance."""
    from .logic import design_decisions, decision_index
    chapters = design_decisions(lesson)
    if not chapters:
        return None
    chapter = chapters[decision_index(lesson, operation_index)]
    return {'id': chapter['id'], 'title': chapter['title'],
            'reasoning': chapter['reasoning'],
            'source': chapter.get('source', 'ai-inferred'),
            'alternatives': list(chapter.get('alternatives') or []),
            'start': chapter['start'], 'end': chapter['end']}
