"""Short authored action lines shared by teacher and participant turns."""


def teacher_line(action):
    return str(action.get('say') or '').strip()


def participant_line(action):
    return str(action.get('you') or '').strip()
