"""Short runs of keys between public walking pages. No generic typeahead."""
from dataclasses import dataclass, field
from typing import Any

from karst41.server.protocol import Frame

# Terminal UI §11, experimental local directions. One deadline for the
# entire sequence, including the time spent waiting for the first page.
HOLD_SECONDS = 2.0


def next_page(page: str, key: str) -> str:
    """The next key must extend a local walk. There are no cycles."""
    if page == 'street' and key == 'm':
        return 'chart'
    if page in ('chart', 'signs') and key == 'r':
        return 'rounds'
    if page == 'chart' and key == 'w':
        return 'signs'
    if page in ('signs', 'rounds') and len(key) == 1 and key in '1234567890':
        return 'cursor'
    if page == 'cursor' and key == 'enter':
        return 'walk'
    if page == 'walk' and key == '>':
        return 'running'
    return ''


def page_of(kind: str, body: dict[str, Any]) -> str:
    if kind == 'zone' and body.get('street'):
        return 'walk' if body.get('walking') else 'street'
    if kind == 'menu':
        if body.get('kind') == 'talker' and body.get('walk_away'):
            return 'talk'
        if body.get('chart'):
            return 'chart'
        if body.get('directory') and body.get('plan'):
            return 'rounds' if body['plan'].get('rounds') else 'signs'
    return ''


@dataclass
class Directions:
    """Never replay on an arbitrary new view or bypass a menu revision."""

    zone: str
    source: str
    waiting: str
    deadline: float
    row: dict[str, Any] | None = None
    point: list[int] | None = None
    keys: list[str] = field(default_factory=list)

    @classmethod
    def after(cls, kind: str, body: dict[str, Any], zone: str, key: str,
              sent: Frame, now: float) -> 'Directions | None':
        source = page_of(kind, body)
        if not source or not zone:
            return None
        name = sent.data.get('name') if sent.type == 'intent' else None
        until = now + HOLD_SECONDS
        if source == 'talk' and name == 'menu_close':
            return cls(zone, source, 'street', until)
        if source == 'street' and sent.type == 'key' and key == 'm' and body.get('on_foot'):
            return cls(zone, source, 'chart', until)
        if name != 'menu_select':
            return None
        page = next_page(source, key)
        if page in ('signs', 'rounds'):
            return cls(zone, source, page, until)
        if source in ('rounds', 'signs') and (page == 'cursor' or key == 'enter'):
            at = body.get('cursor')
            n = (int(key) - 1) % 10 if page == 'cursor' else at
            if type(n) is not int or not 0 <= n < len(body['rows']) or n >= len(body['plan']['points']):
                return None
            if key == 'enter':
                return cls(zone, source, 'walk', until, body['rows'][n])
            if n != at:
                return cls(zone, source, 'cursor', until, body['rows'][n], body['plan']['points'][n])
        return None

    def hold(self, key: str, now: float) -> bool:
        page = self.waiting
        for queued in self.keys:
            page = next_page(page, queued)
        if now >= self.deadline or not next_page(page, key):
            return False
        self.keys.append(key)
        return True

    def ready(self, kind: str, body: dict[str, Any]) -> bool | None:
        """True for the expected page, None for the old page, False to drop."""
        page = page_of(kind, body)
        if page in ('street', 'walk'):
            if (body.get('me', {}).get('zone') != self.zone or body.get('boarding')
                    or body.get('me', {}).get('channel')):
                return False
        elif page == 'chart':
            if body['chart']['origin'] != self.zone:
                return False
        elif page in ('signs', 'rounds') and body['plan']['zone'] != self.zone:
            return False
        if self.waiting == 'cursor':
            at = body.get('cursor')
            return bool(page == self.source and type(at) is int and 0 <= at < len(body['rows'])
                        and body['rows'][at] == self.row and body['plan']['points'][at] == self.point)
        if page == self.source:
            return None
        if page != self.waiting:
            return False
        if page == 'walk':
            walk = body['walking']
            return bool(self.row and self.row['cells'][0] == walk['title']
                        and walk.get('pace') == '>' and not walk.get('running'))
        if page == 'street':
            return bool(body.get('on_foot'))
        return True
