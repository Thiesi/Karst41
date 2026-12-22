"""Server-owned terminal, market and anonymous bounty menus."""

from dataclasses import dataclass, field, replace
from math import ceil
from typing import Any

from karst41.server.clock import TICK_HZ
from karst41.server.interaction import Interaction, object_interaction
from karst41.server.loop import TickContext
from karst41.server.items import ItemInstance
from karst41.server.market import Listing, bounty_terms, listing_terms
from karst41.server.protocol import Frame
from karst41.server.quality import detail
from karst41.server.rules.market import BOUNTY_MIN_TARGET_GRADE, LISTING_EXPIRIES, MARKET_ACTION_SECONDS, fee
from karst41.server.sessions import MARKET_PER_SECOND, Session
from karst41.layout import compute as screen_layout, wrapped
from karst41.server.wake import menu, pages
from karst41.server.world.simulation import MENU_TIMEOUT_SECONDS


# Terminal UI 4: bound each view while retaining the full market history.
MENU_PAGE_ROWS = 12
DURATIONS = ('24 hours', '72 hours', 'Seven days')


@dataclass(frozen=True)
class Quote:
    """Held only on the server. In particular never publish the bid ID."""

    caller: str
    bank: int
    title: str
    subject: str
    amounts: tuple[tuple[str, int], ...]
    note: str
    picture: str = ''
    item: ItemInstance | None = None
    other: str = ''
    high_id: str = ''
    expires: float | None = None


@dataclass
class Panel:
    kind: str
    terminal: str
    opened: int
    cursor: int = 0
    mine: bool = False
    class_: str = 'all'
    sort: str = 'price'
    selected: str = ''
    form: dict[str, Any] = field(default_factory=dict)
    confirmation: tuple[str, dict[str, Any], Quote] | None = None


class Views:
    def __init__(self, owner: Any) -> None:
        self.owner = owner
        self.menus: dict[str, Panel] = {}
        self.prompts: dict[str, tuple[str, str]] = {}
        self.requests: dict[str, list[str]] = {}
        self.serial = 0
        previous = owner.sim.crew_view
        def decorate(session: Session, body: dict[str, Any]) -> None:
            previous(session, body)
            try:
                terminal = owner.terminal(session)
            except ValueError:
                return
            # F9 also works at the two terminals which advertise a specific service.
            notices = getattr(getattr(terminal, 'spec', None), 'params', {}).get('notices')
            body['hint'] = body.get('hint', '')+('  F9 notices' if notices else '  F9 services')
        owner.sim.crew_view = decorate

    def close(self, session: Session) -> None:
        self.menus.pop(session.id, None)
        self.prompts.pop(session.id, None)
        session.pending_prompts.pop('market', None)
        self.owner.sim.external_views.pop(session.id, None)

    def label(self, pid: str) -> str:
        player = self.owner.game.players.get(pid)
        return f'{player.name} / {player.bbs_handle}' if player else 'Retired character'

    def item_detail(self, iid: str) -> str:
        return self.item_text(self.owner.commerce.items[iid])

    def item_text(self, item: ItemInstance) -> str:
        template = self.owner.commerce.content.items[item.template]
        condition = f'Qty {item.stack}'
        if template.weapon and template.weapon.ammo:
            ammo = self.owner.commerce.content.items[template.weapon.ammo]
            condition += f'  Uses carried {ammo.name}'
        if template.consumable:
            condition += f'  Charges {item.charges}'
        if item.health is not None:
            condition += f'  Drone health {item.health}'
        return f'{template.name}\n{detail(template,item.quality)}\n{condition}'

    def listing_item(self, listing: Any) -> ItemInstance:
        return (ItemInstance.from_record(listing.item_snapshot) if listing.item_snapshot
                else self.owner.commerce.items[listing.item])

    def listings(self, session: Session, panel: Panel) -> list[Listing]:
        owner, now = self.owner, self.owner.now()
        rows = [v for v in owner.market.listings.values()
                if (v.seller == session.player_id if panel.mine else v.status == 'open' and v.expires_at > now)]
        if panel.class_ != 'all':
            rows = [v for v in rows if self.listing_template(v).class_ == panel.class_]
        rows.sort(key=lambda v: ((v.expires_at if panel.sort == 'expiry' else
            owner.market.highest(v.id).amount if owner.market.highest(v.id) else v.ask), v.id))
        return rows

    def listing_template(self, listing: Listing) -> Any:
        template = (listing.item_snapshot['template'] if listing.item_snapshot
                    else self.owner.commerce.items[listing.item].template)
        return self.owner.commerce.content.items[template]

    def listing_rows(self, listings: list[Listing]) -> list[dict[str, Any]]:
        owner, now = self.owner, self.owner.now()
        return [{'id': v.id, 'cells': [self.listing_template(v).name,
                str(owner.market.highest(v.id).amount if owner.market.highest(v.id) else v.price or v.ask),
                f'Expiry: {max(0, ceil(v.expires_at - now))} s' if v.status == 'open' else v.status,
                self.label(v.seller)]} for v in listings]

    def rows(self, session: Session, panel: Panel) -> list[dict[str, Any]]:
        if panel.confirmation:
            return [{'id': 'confirm', 'cells': [panel.confirmation[2].title]}]
        owner, pid = self.owner, session.player_id
        player = owner.game.players[pid]
        if panel.kind == 'terminal':
            # G5: the Notices row leads where there are notices, so F9 then Enter reads them.
            return [*([{'id': 'notices', 'cells': ['Notices', 'What is posted here']}]
                      if self.notices(session, panel) else []),
                    {'id': 'market', 'cells': ['Market', 'Listings, bids and delivery']},
                    {'id': 'bounties', 'cells': ['Bounties', 'Prices on local names']},
                    {'id': 'jack', 'cells': ['Jack in', 'Your body stays here']},
                    {'id': 'collect', 'cells': ['Collect', 'Your protected market deliveries']},
                    {'id': 'forecast', 'cells': ['Forecasts', 'City events and held information']}]
        if panel.kind == 'expiry':
            return [{'id': str(s), 'cells': [label]} for s, label in zip(LISTING_EXPIRIES, DURATIONS)]
        if panel.kind == 'items':
            return [{'id': iid, 'cells': [owner.commerce.content.items[owner.commerce.items[iid].template].name,
                    f'{owner.commerce.items[iid].quality:.0%}']} for iid in player.inventory
                    if owner.listable(player, owner.commerce.items[iid])]
        if panel.kind == 'collect':
            entries = owner.lat.interlock.state.get('impounds', {}).get(pid, {}).get('items', {})
            return [{'id': iid, 'cells': [owner.commerce.content.items[owner.commerce.items[iid].template].name,
                    'No fee']} for iid, entry in entries.items() if entry.get('source') == 'market']
        if panel.kind == 'targets':
            return [{'id': p.id, 'cells': [p.name, p.bbs_handle, f'Grade {p.grade}']}
                    for p in sorted(owner.game.players.values(), key=lambda p: (p.name, p.id))
                    if p.origin == player.origin and p.id not in owner.game.deleting
                    and p.id not in owner.game.unread_ids]  # S48: no price on an unread body.
        if panel.kind == 'bounties':
            targets: dict[str, list[Any]] = {}
            for row in owner.bounties.rows.values():
                if row.status == 'active' and row.expires_at > owner.now():
                    targets.setdefault(row.target, []).append(row)
            return [{'id': target, 'cells': [self.label(target), str(sum(r.chits for r in rows)),
                    f'{len({r.poster for r in rows})} posters']} for target, rows in sorted(targets.items())]
        return self.listing_rows(self.listings(session, panel))

    def market_keys(self, session: Session, panel: Panel, selected: str) -> list[tuple[str, str]]:
        """Advertise real choices. The transaction still checks the live listing."""
        keys = []
        if selected:
            listing = self.owner.market.listings[selected]
            high = self.owner.market.highest(listing.id)
            if listing.status == 'open' and listing.expires_at > self.owner.now():
                if session.player_id == listing.seller:
                    if not high:
                        keys.append(('k', 'cancel'))
                else:
                    minimum = high.amount + 1 if high else listing.ask
                    if listing.buyout is None or minimum < listing.buyout:
                        keys.append(('d', 'bid'))
                    if listing.buyout is not None:
                        keys.append(('u', 'buyout'))
        return [*keys, ('l', 'list'), ('m', 'open' if panel.mine else 'mine'),
                ('c', 'collect'), ('f', 'class'), ('s', 'sort')]

    def exchange_board(self, session: Session, panel: Panel, total: int, cursor: int) -> dict[str, Any]:
        actor = self.owner.sim.avatars[session.user_id].actor
        place = self.owner.game.world.zones[actor.zone]
        desk = place.objects.get(panel.terminal)
        name = desk.spec.params.get('name') if desk else None
        player = self.owner.game.players[session.player_id]
        board = {'kind': panel.kind, 'address': name or place.template.meta.name,
                 'bank': player.chits_bank, 'total': total, 'number': cursor + 1 if total else 0}
        if panel.kind == 'market':
            board.update(group=panel.class_.replace('_', ' '), order=panel.sort)
        return board

    def quote(self, session: Session, action: str, args: dict[str, Any]) -> Quote:
        owner = self.owner
        pid = session.player_id
        player = owner.game.players[pid]
        bank = player.chits_bank
        other = high_id = picture = ''
        expires = item = None
        amounts: list[tuple[str, int]] = []

        def debit(label: str, total: int, held: int = 0) -> None:
            due = total - held
            if due > bank:
                raise ValueError(f'You need {due} banked chits. You have {bank}.')
            amounts.append((label, total))
            if held:
                amounts.extend([('Already held', held), ('From your bank now', due)])
            amounts.append(('Bank after', bank - due))

        if action == 'post':
            target = owner.game.players[args['target']]
            if (target.origin != player.origin or target.id in owner.game.deleting
                    or target.id in owner.game.unread_ids):
                raise ValueError('Choose a character on this origin.')
            bounty_terms(target.grade, args['chits'])
            other, title = target.id, 'POST A BOUNTY'
            subject = f'{self.label(other)}\nGrade {target.grade}'
            debit('Bounty', args['chits'])
            note = 'Your name stays off the board. The usual combat rules apply.'
        elif action in ('list', 'collect'):
            item = owner.commerce.items[args['item']]
            if action == 'list':
                if not owner.listable(player, item):
                    raise ValueError('Choose a loose item in your kit.')
                price, buy = args['price'], args['buyout']
                listing_terms(price, buy, args['expiry'])
                duration = DURATIONS[LISTING_EXPIRIES.index(args['expiry'])]
                title = 'LIST FOR ' + duration.upper()
                amounts.extend([('Asking price', price), ('Net at ask', price - fee(price))])
                if buy is not None:
                    amounts.extend([('Buyout', buy), ('Buyout net', buy - fee(buy))])
                note = 'Kestrel takes a 5% fee, rounded up. A bid locks the sale.'
                if buy is None:
                    note = 'No buyout. ' + note
            else:
                entries = owner.lat.interlock.state.get('impounds', {}).get(pid, {}).get('items', {})
                if entries.get(item.id, {}).get('source') != 'market' or item.owner != 'impound:' + pid:
                    raise ValueError('Choose your own market delivery.')
                title = 'COLLECT'
                note = 'No fee. If you cannot carry it, the item stays here.'
            subject = self.item_text(item)
        else:
            sale = owner.market.active(args['listing'], owner.now())
            other, expires = sale.seller, sale.expires_at
            high = owner.market.highest(sale.id)
            high_id = high.id if high else ''
            item = owner.commerce.items[sale.item]
            shown = self.listing_item(sale)
            if item.owner != 'market' or replace(item, owner=shown.owner) != shown:
                raise ValueError('The goods have changed. Choose again.')
            subject = self.item_text(item)
            if action == 'cancel':
                if pid != other or high:
                    raise ValueError('You can only cancel your own listing before anyone bids.')
                title = 'TAKE BACK'
                note = 'The item returns to your kit. Its weight counts again.'
            else:
                subject += '\nSeller ' + self.label(other)
                held = high.amount if high and high.bidder == pid else 0
                if action == 'bid':
                    owner.market.bid_terms(sale, pid, args['chits'])
                    title = 'BID'
                    debit('Bid', args['chits'], held)
                    note = 'If someone bids higher, the bank gives you the money back.'
                elif action == 'buyout' and sale.buyout is not None and pid != other:
                    title = 'BUY OUT'
                    debit('Buyout total', sale.buyout, held)
                    note = 'C collects it free at a terminal or Kestrel bank.'
                else:
                    raise ValueError('That listing is unavailable.')
            subject += f'\nAsk {sale.ask}    Buyout {sale.buyout or "none"}'
            if high and high.bidder != pid:
                subject += f'    Highest bid {high.amount}'
        if item:
            picture = owner.commerce.content.items[item.template].illustration
            item = replace(item)  # Keep the condition as it was, even after an in-place change.
        return Quote(pid, bank, title, subject, tuple(amounts), note, picture, item, other, high_id, expires)

    def current(self, session: Session, action: str, args: dict[str, Any], quote: Quote) -> bool:
        try:
            return self.quote(session, action, args) == quote
        except (ValueError, KeyError):
            return False

    def offer(self, session: Session, panel: Panel, action: str, **args: Any) -> None:
        panel.confirmation = action, args, self.quote(session, action, args)

    def receipt(self, session: Session, panel: Panel) -> dict[str, Any]:
        action, args, quote = panel.confirmation
        rows = self.rows(session, panel)
        board = self.exchange_board(session, panel, 1, 0)
        board['kind'] = 'confirm'
        if not self.current(session, action, args, quote):
            # Leave no Y on an expired quote, even when the row now
            # belongs to someone else. The caller can still back out.
            heading = 'TERMS CHANGED'
            note = 'Nothing transferred. Esc/B returns to the street.'
            body = menu(heading, rows, 0, note, 'Esc/B back')
            body['actions'] = []
            board.update(subject=heading, amounts=[], note=note)
        else:
            amounts = [f'{label}: {amount}.' for label, amount in quote.amounts]
            detail = '\n'.join([quote.subject, *amounts, quote.note])
            body = menu(quote.title, rows, 0, detail, 'Y confirm  Esc/B returns')
            body['actions'] = [{'key': 'y', 'label': 'confirm'}]
            board.update(subject=quote.subject, amounts=[list(pair) for pair in quote.amounts],
                         note=quote.note, picture=quote.picture)
            if quote.expires is not None:
                board['clock'] = f'Expiry: {max(0, ceil(quote.expires - self.owner.now()))} s'
        body['clear_prompt'] = True
        body['exchange_board'] = board
        return body

    def body(self, session: Session, panel: Panel) -> dict[str, Any]:
        if panel.confirmation:
            return self.receipt(session, panel)
        if panel.kind == 'market':
            listings = self.listings(session, panel)
            total = len(listings)
            cursor = min(panel.cursor, max(0, total-1))
            start = cursor//MENU_PAGE_ROWS*MENU_PAGE_ROWS
            row = listings[cursor].id if listings else ''
            rows = self.listing_rows(listings[start:start+MENU_PAGE_ROWS])
        else:
            all_rows = self.rows(session, panel)
            total = len(all_rows)
            cursor = min(panel.cursor, max(0, total-1))
            start = cursor//MENU_PAGE_ROWS*MENU_PAGE_ROWS
            row = all_rows[cursor]['id'] if all_rows else ''
            rows = all_rows[start:start+MENU_PAGE_ROWS]
        text = 'Market money uses your bank. Esc/B returns. The street stays active.'
        help_asset = self.owner.commerce.content.text.get('text-market-help')
        if help_asset:
            text = ' '.join(help_asset.body.split())
        picture = ''
        market = self.market_keys(session, panel, row) if panel.kind == 'market' else []
        actions = '  '.join(['Esc/B', *(f'{key.upper()} {label}' for key, label in market)])
        if panel.kind == 'market' and row:
            listing = self.owner.market.listings[row]
            item = self.listing_item(listing)
            highest = self.owner.market.highest(listing.id)
            picture = self.listing_template(listing).illustration
            yours = ' (yours)' if highest and highest.bidder == session.player_id else ''
            details = [self.item_text(item), 'Seller ' + self.label(listing.seller),
                       f'Ask {listing.ask}    Buyout {listing.buyout or "none"}']
            if listing.status == 'sold':
                details.append(f'Sold for {listing.price} chits. Your bank received {listing.price - fee(listing.price)}.')
                details.append(f'Kestrel fee {fee(listing.price)}.')
            elif listing.status != 'open':
                details.append('Listing ' + listing.status + '.')
            else:
                details.append(f'Highest bid {highest.amount if highest else "none"}{yours}')
                if listing.seller == session.player_id:
                    details.append('A bid locks this item in the market.' if highest else 'K takes this item back.')
            text = '\n'.join(details)
        elif panel.kind in ('items', 'collect'):
            if row:
                text = self.item_detail(row)
                picture = self.owner.commerce.content.items[self.owner.commerce.items[row].template].illustration
                actions = 'Enter choose  Esc/B returns'
            else:
                actions = 'Esc/B returns'
                text = ('Your next purchase will wait in impound. Collection is free.'
                        if panel.kind == 'collect' else
                        'Nothing loose to sell. Secured, equipped or bound goods stay with you.')
        elif panel.kind == 'bounties':
            text = ('Posters are anonymous. Choose a local name of grade 5 or above. '
                    'Normal combat, Marked and recovery rules still apply.')
            actions = 'P post  Esc/B returns'
        elif panel.kind == 'targets':
            text, actions = 'Choose a local character. Targets require grade 5.', 'Enter choose  Esc/B returns'
        elif panel.kind == 'expiry':
            text, actions = 'Choose the listing duration.', 'Enter choose  Esc/B returns'
            if panel.form.get('item') in self.owner.commerce.items and 'price' in panel.form:
                item = self.owner.commerce.items[panel.form['item']]
                label = self.owner.commerce.content.items[item.template]
                picture = label.illustration
                text = (f'{label.name}   x{item.stack}\nAsk {panel.form["price"]}   '
                        f'Buyout {panel.form.get("buyout") or "none"}\n' + text)
        elif panel.kind == 'terminal':
            text, actions = 'Public services. Jacking leaves your body here.', 'M market  O bounty  J jack  C collect  V forecast  Esc/B'
            if self.notices(session, panel):
                actions = 'N notices  '+actions
        empty = {'bounties': 'No active bounties.', 'items': 'No goods to list.',
                 'collect': 'No deliveries waiting.'}.get(panel.kind, 'No entries.')
        if panel.kind == 'market':
            empty = ('No listings in this class.' if panel.class_ != 'all' else
                     'You have no listings.' if panel.mine else 'No open listings.')
        body = menu('MY LISTINGS' if panel.mine and panel.kind == 'market' else panel.kind.upper(),
                    rows or [{'id': '', 'cells': [empty]}],
                    cursor-start, text, actions)
        body['page'] = start//MENU_PAGE_ROWS+1
        body['pages'] = max(1, (total+MENU_PAGE_ROWS-1)//MENU_PAGE_ROWS)
        keys = {'terminal': [*([('n', 'notices')] if panel.kind == 'terminal' and self.notices(session, panel) else []),
                             ('m', 'market'), ('o', 'bounties'), ('j', 'jack'), ('c', 'collect'), ('v', 'forecast')],
            'market': market,
            'bounties': [('p', 'post')], 'items': [('enter', 'choose')],
            'collect': [('enter', 'collect')], 'targets': [('enter', 'choose')],
            'expiry': [('enter', 'choose')]}[panel.kind]
        if not rows and panel.kind in ('items', 'collect'):
            keys = []
        body['actions'] = [{'key': k, 'label': label} for k, label in keys]
        if body['actions'] and body['actions'][0]['key'] == 'n' and panel.kind == 'terminal':
            # Presentation lead (#378 7446340174): the Notices row is under the cursor and
            # the bottom line names N, so the panel's own key row lets it go first.
            body['actions'][0]['yields'] = True
        body['columns'] = {'market': ['Item', 'Bid/ask', 'Time', 'Seller'],
            'bounties': ['Name / handle', 'Chits', 'Posters'], 'targets': ['Name', 'Handle', 'Grade'],
            'items': ['Item', 'Quality'], 'collect': ['Item', 'Collection'],
            'terminal': ['Service', 'Use'], 'expiry': ['Duration']}[panel.kind]
        body['exchange_board'] = self.exchange_board(session, panel, total, cursor)
        if picture:
            body['exchange_board']['picture'] = picture
        body['clear_prompt'] = session.id not in self.prompts
        return body

    def notice_pages(self, session: Session, panel: Panel) -> list[list[str]]:
        """The open terminal's notices, wrapped whole and paged like a `read` offer's page."""
        page = screen_layout(session.caps['width'], session.caps['height']).briefing
        return pages(wrapped('\n\n'.join(self.notices(session, panel)), page.width), page.rows)

    def notice_page(self, session: Session, panel: Panel) -> dict[str, Any]:
        """#316 step 2 (G5): the flowed `text` page the dialogue `read` offer uses (7446273791)."""
        book = self.notice_pages(session, panel)
        index = min(panel.cursor, len(book)-1)
        zone = self.owner.game.world.zones.get(self.owner.sim.avatars[session.user_id].actor.zone)
        obj = zone.objects.get(panel.terminal) if zone else None
        name = str(obj.spec.params.get('name', 'Notices')) if obj is not None else 'Notices'
        # Presentation lead (#378 7446340174): `(n/m)` only when there is more than one page.
        count = f' ({index+1}/{len(book)})' if len(book) > 1 else ''
        return {'title': f'{name.upper()} - NOTICES{count}', 'lines': book[index],
                'flow': True, 'page': 1, 'pages': 1,
                'hint': 'Any key continues  Esc/B returns', 'clear_prompt': True}

    def turn_notices(self, session: Session, panel: Panel, key: str) -> None:
        """Esc/B, or any key on the last page, returns to the services rows; any other key turns the page."""
        if key not in ('escape', 'b') and panel.cursor+1 < len(self.notice_pages(session, panel)):
            panel.cursor += 1
            return
        panel.kind, panel.cursor = 'terminal', 0

    def notices(self, session: Session, panel: Panel) -> tuple[str, ...]:
        """#316 step 2 (G5, technical lead 7434784867): the open terminal's notices, if it carries any."""
        avatar = self.owner.sim.avatars.get(session.user_id)
        zone = self.owner.game.world.zones.get(avatar.actor.zone) if avatar and avatar.actor.zone else None
        obj = zone.objects.get(panel.terminal) if zone else None
        return tuple(obj.spec.params.get('notices', ())) if obj is not None else ()

    def prompt(self, session: Session, field: str, label: str) -> None:
        self.serial += 1
        token = f'market:{session.id}:{self.serial}'
        self.prompts[session.id] = token, field
        session.pending_prompts['market'] = token
        session.send(Frame('prompt', {'id': token, 'kind': 'line', 'label': label, 'max_len': 12}))

    def line(self, session: Session, panel: Panel, text: str, field: str) -> None:
        amount = None if field == 'buyout' and not text.strip() else int(text)
        if field in ('price', 'buyout'):
            panel.form[field] = amount
            if field == 'price':
                self.prompt(session, 'buyout', 'Buyout chits; blank means none')
            else:
                panel.kind, panel.cursor = 'expiry', 0
        elif field == 'bid':
            self.offer(session, panel, 'bid', listing=panel.selected, chits=amount)
        else:
            self.offer(session, panel, 'post', target=panel.selected, chits=amount)

    def submit(self, session: Session, action: str, args: dict[str, Any], tick: int,
               quote: Quote | None = None) -> None:
        if not session.allow('market', tick, MARKET_PER_SECOND, MARKET_ACTION_SECONDS):
            raise ValueError('One market or bounty action per second.')
        self.owner.request(session, action, args, quote=quote)

    def act(self, session: Session, panel: Panel, key: str, row: str, tick: int) -> None:
        owner = self.owner
        if panel.confirmation:
            if key == 'y':
                action, args, quote = panel.confirmation
                if not self.current(session, action, args, quote):
                    raise ValueError('Terms changed. Nothing transferred.')
                self.submit(session, action, {**args, 'terminal': panel.terminal}, tick, quote)
                panel.confirmation = None
                panel.kind = 'bounties' if action == 'post' else 'collect' if action == 'collect' else 'market'
            return
        if panel.kind == 'terminal':
            notices = self.notices(session, panel)
            choice = {'m': 'market', 'o': 'bounties', 'j': 'jack', 'c': 'collect', 'v': 'forecast',
                      **({'n': 'notices'} if notices else {})}.get(key, row if key == 'enter' else '')
            if choice == 'notices' and notices:
                # Technical lead 7446273791 (head review 7446198834): the notices on a page of
                # their own, each whole, and each also logged once (P12) for scrollback.
                panel.kind, panel.cursor = 'notices', 0
                for notice in notices:
                    owner.sim.log(session, notice)
            elif choice == 'jack':
                self.close(session)
                owner.lat.jack_in(session, panel.terminal)
            elif choice == 'forecast':
                self.close(session)
                owner.core.events.views.open(session)
            elif choice in ('market', 'bounties', 'collect'):
                panel.kind, panel.cursor = choice, 0
            return
        if panel.kind == 'expiry' and key == 'enter' and row:
            self.offer(session, panel, 'list', **panel.form, expiry=int(row))
        elif panel.kind == 'items' and key == 'enter' and row:
            panel.form = {'item': row}
            self.prompt(session, 'price', 'Asking chits')
        elif panel.kind == 'collect' and key in ('enter', 'c') and row:
            self.offer(session, panel, 'collect', item=row)
        elif panel.kind == 'targets' and key == 'enter' and row:
            if owner.game.players[row].grade < BOUNTY_MIN_TARGET_GRADE:
                raise ValueError('Nobody pays for a Wake.')
            panel.selected = row
            self.prompt(session, 'bounty', 'Bounty chits; minimum 100')
        elif panel.kind == 'bounties' and key == 'p':
            panel.kind, panel.cursor = 'targets', 0
        elif panel.kind == 'market':
            if key == 'l':
                panel.kind, panel.cursor = 'items', 0
            elif key == 'c':
                panel.kind, panel.cursor = 'collect', 0
            elif key == 'm':
                panel.mine, panel.cursor = not panel.mine, 0
            elif key == 's':
                panel.sort = 'expiry' if panel.sort == 'price' else 'price'
            elif key == 'f':
                classes = ['all', *sorted({v.class_ for v in owner.commerce.content.items.values()})]
                panel.class_, panel.cursor = classes[(classes.index(panel.class_)+1)%len(classes)], 0
            elif key == 'd' and row:
                panel.selected = row
                self.prompt(session, 'bid', 'Bid chits')
            elif key in ('u', 'k') and row:
                self.offer(session, panel, 'buyout' if key == 'u' else 'cancel', listing=row)

    def available(self, session: Session) -> bool:
        return (self.owner.commerce.ready(session) and not session.pending_prompts
                and session.id not in self.owner.sim.external_views and session.id not in self.owner.sim.maps)

    def terminal_interaction(self, session: Session, frame: Frame) -> Interaction | None:
        """The ordinary physical E fallback. A named desk leads with its work."""
        choice = self.owner.lat.terminal_interaction(session, frame)
        if not choice or not choice.value or choice.actor_id or not choice.value.spec.params.get('desk'):
            return choice
        if not self.available(session):
            return Interaction(kind='desk')
        return replace(object_interaction(choice.value), kind='desk')

    def terminal_input(self, session: Session, frame: Frame, tick: int, *,
                       interaction: Interaction | None = None) -> bool:
        if not interaction or interaction.kind != 'desk':
            return self.owner.lat.terminal_input(session, frame, tick, interaction=interaction)
        if interaction.value and self.available(session):
            # Neither the service nor the terminal comes from the caller.
            # Nothing changes hands here. The normal market menu owns writes.
            try:
                terminal = self.owner.terminal(session, interaction.value.spec.id)
            except ValueError:
                return True
            if terminal is interaction.value:
                self.menus[session.id] = Panel(terminal.spec.params['desk'], terminal.spec.id, tick)
        return True

    def interaction(self, session: Session, frame: Frame) -> Interaction | None:
        return Interaction() if session.player_id in self.owner.game.players and session.id in self.menus else None

    def input(self, session: Session, frame: Frame, tick: int, *, interaction: Interaction | None = None) -> bool:
        if session.player_id not in self.owner.game.players:
            return False
        name = frame.data.get('name', '') if frame.type == 'intent' else ''
        key = frame.data.get('k', '').lower() if frame.type == 'key' else ''
        args = frame.data.get('args', {})
        panel = self.menus.get(session.id)
        bank_menu = self.owner.commerce.menus.get(session.id)
        selection_key = str(args.get('key', 'enter')).lower()
        bank_collect = bool(name == 'menu_select' and bank_menu and bank_menu.kind == 'bank'
            and (selection_key == 'c' or selection_key == 'enter' and args.get('row') == 'market_delivery'))
        try:
            if key == 'f9' and not panel:
                if not self.available(session):
                    return False
                try:
                    terminal = self.owner.terminal(session)
                except ValueError:
                    return False
                self.menus[session.id] = Panel('terminal', terminal.spec.id, tick)
                return True
            if name in ('market.open', 'bounty.open'):
                terminal = self.owner.terminal(session, args.get('terminal', ''))
                self.menus[session.id] = Panel('market' if name == 'market.open' else 'bounties', terminal.spec.id, tick)
                return True
            actions = {'market.list': 'list', 'market.bid': 'bid', 'market.buyout': 'buyout',
                       'market.cancel': 'cancel', 'market.collect': 'collect', 'bounty.post': 'post'}
            if name in actions or bank_collect or panel and name == 'menu_select':
                request = frame.data.get('request_id', '')
                if (not request or request in self.requests.get(session.id, [])
                        or not session.fresh(frame.data.get('expected_revision'))):
                    return True
                self.requests.setdefault(session.id, []).append(request)
                self.requests[session.id] = self.requests[session.id][-128:]
                if bank_collect:
                    rows = self.owner.commerce.body(session, bank_menu)['rows']
                    row = rows[min(bank_menu.cursor, len(rows)-1)]['id'] if rows else ''
                    if args.get('row') != row:
                        return True
                    self.owner.terminal(session, bank_menu.target, bank=True)
                    self.owner.commerce.close(session)
                    self.menus[session.id] = Panel('collect', bank_menu.target, tick)
                    return True
                if name in actions:
                    self.submit(session, actions[name], args, tick)
                    return True
            if not panel:
                return False
            if panel.kind == 'notices':
                # A text page: keys turn it or return; its menu intents have no rows to act on.
                if key or name == 'menu_close':
                    self.turn_notices(session, panel, key or 'escape')
                return True
            if name in ('menu_close', 'prompt_cancel') or key in ('escape', 'b'):
                self.close(session)
            elif frame.type == 'line':
                prompt = self.prompts.get(session.id)
                if prompt and frame.data['id'] == prompt[0]:
                    self.prompts.pop(session.id)
                    session.pending_prompts.pop('market', None)
                    self.line(session, panel, frame.data['text'], prompt[1])
            elif name == 'menu_cursor' and type(args.get('delta')) is int:
                panel.cursor = max(0, min(panel.cursor+args['delta'], max(0, len(self.rows(session,panel))-1)))
            elif name == 'menu_select':
                rows = self.rows(session, panel)
                row = rows[min(panel.cursor, len(rows)-1)]['id'] if rows else ''
                if args.get('row') == row:
                    self.act(session, panel, str(args.get('key', 'enter')).lower(), row, tick)
            return True
        except (ValueError, KeyError, TypeError) as exc:
            self.owner.commerce.toast(session, str(exc) if isinstance(exc,ValueError) else 'Read the current market screen.')
            return True

    def tick(self, ctx: TickContext) -> None:
        for sid, panel in tuple(self.menus.items()):
            session = self.owner.game.sessions.active.get(sid)
            if not session or session.closed:
                self.menus.pop(sid)
                self.owner.sim.external_views.pop(sid, None)
                continue
            try:
                self.owner.terminal(session, panel.terminal, bank=panel.kind == 'collect')
                actor = self.owner.sim.avatars[session.user_id].actor
                if (ctx.tick-panel.opened >= MENU_TIMEOUT_SECONDS*TICK_HZ
                        and self.owner.game.world.zones[actor.zone].allows_hostile(actor.position)):
                    raise ValueError('Your market screen closes. The street stays active.')
            except (ValueError, KeyError):
                self.close(session)
                continue
            self.owner.sim.external_views[sid] = (('text', self.notice_page(session, panel)) if panel.kind == 'notices'
                                                  else ('menu', self.body(session, panel)))
        self.requests = {sid: ids for sid, ids in self.requests.items() if sid in self.owner.game.sessions.active}
