"""#338: what commerce has in flight, for acceptance drivers that stage writes.

A fixture's own write is refused ("The city is busy. Try again.") while
another commit is pending. The snapshot names each pending entry's writer:
its commit callback's qualified name, or a player action and its name.
"""

from typing import Any


def callback_chain(callback: Any) -> str:
    """The commit callback and the ones it wraps (join_state keeps the
    original as `previous`), as module.qualname, outermost first."""
    names, seen = [], set()
    while callable(callback) and id(callback) not in seen:
        seen.add(id(callback))
        names.append(f"{getattr(callback, '__module__', '?')}.{getattr(callback, '__qualname__', type(callback).__name__)}")
        cells = dict(zip(getattr(getattr(callback, '__code__', None), 'co_freevars', ()), callback.__closure__ or ()))             if getattr(callback, '__closure__', None) else {}
        inner = cells.get('previous')
        callback = inner.cell_contents if inner is not None else None
    return ' <- '.join(names)


def commerce_snapshot(commerce: Any) -> dict[str, Any]:
    def writer(entry: Any) -> str:
        if isinstance(entry, tuple):
            return f'player action {entry[1]}'
        if hasattr(entry, 'action'):  # A queued PlayerJob: name the action it wraps.
            return 'player job ' + writer(entry.action)
        return callback_chain(entry)
    return {'pending': bool(commerce.pending), 'waiting': [writer(job) for job in commerce.waiting],
            'outbox': [{'player_id': effect.get('player_id'), 'session': effect.get('session'),
                        'message': effect.get('message'), 'patch': sorted(effect.get('patch') or {}),
                        'player_patches': sorted(effect.get('player_patches') or {}),
                        'joined': sorted(key for key in effect if key.endswith('_state')),
                        'items': len(effect.get('items') or {}), 'delete_items': len(effect.get('delete_items') or ()),
                        'writer': callback_chain(effect['callback']) if effect.get('callback') else 'player action (session)'}
                       for effect in commerce.outbox]}
