"""Server-independent PostStori rules. State consists only of JSON values."""
from collections import Counter
from itertools import combinations, product
from fractions import Fraction
from random import Random
from time import time

import economy
import star_finances

FIELDS = {
    'Bakery': ('🧁', 'Making Batter', 'Using the Oven', 'Measuring Ingredients', 'Decorating'),
    'School': ('📚', 'Reading', 'Writing', 'Math', 'Teaching'),
    'Car Factory': ('🚗', 'Designing Cars', 'Building Engines', 'Putting Cars Together', 'Testing Cars'),
    'House': ('🏠', 'Planning Houses', 'Building Walls', 'Plumbing', 'Electricity'),
    'Clinic': ('🩺', 'Caring for Patients', 'Checking Health', 'Giving Treatment', 'Using Medical Tools'),
    'Farm': ('🌱', 'Planting', 'Watering', 'Caring for Animals', 'Harvesting'),
    'Airplane': ('✈️', 'Designing Airplanes', 'Building Wings', 'Building Engines', 'Testing Airplanes'),
}
CHARACTERS = {'Bee': '🐝', 'Fly': '🪰', 'Beetle': '🪲', 'Ladybug': '🐞'}
GENERAL = 'General Skills'
CAP = 6
ACTIONS = 2
GENERAL_TYPES = ('Money Skill', 'Management Skill')
PROJECT_SIZE = 4
GAME_LENGTHS = {'short': 1, 'full': 2}
SQUARES = {
    'Start': (0,), 'Get a Skill': (2, 6, 10, 15, 19, 23, 28, 33),
    'Lose a Skill': (7, 18, 30), 'Swap Skills': (4, 14, 21, 32),
    'Change Plans': (12, 25), 'Life Event Card': (9, 17, 27, 35),
}
ICONS = {'Start': '🏁', 'Get a Skill': '＋', 'Lose a Skill': '−', 'Swap Skills': '⇄',
         'Change Plans': '↻', 'Life Event Card': '⚡', 'Neutral': ''}
BOARD = [next((label for label, cells in SQUARES.items() if i in cells), 'Neutral') for i in range(36)]
REPAIR_EVENTS = {
    'repair_bakery': ('Bakery', 'Equipment Breakdown'),
    'repair_school': ('School', 'School Repairs'),
    'repair_cars': ('Car Factory', 'Factory Repairs'),
    'repair_house': ('House', 'Roof Repairs'),
    'repair_clinic': ('Clinic', 'Clinic Repairs'),
    'repair_farm': ('Farm', 'Tractor Repairs'),
    'repair_airplane': ('Airplane', 'Airplane Repairs'),
}
EVENTS = ('lucky', 'surprise', 'oops', 'slow', 'field_gain', 'field_gain', 'field_loss',
          'field_loss', 'skill_gain', 'skill_gain', 'skill_loss', 'skill_loss', 'mine', 'yours', 'extra_move',
          *REPAIR_EVENTS)
AWARDS = ('Highest Net Worth', 'Best Team Player', 'Skill Explorer', 'Best Builder')
PROPERTY_VALUE_ROUNDS = 6


class RuleError(ValueError):
    pass


def require(condition, message='That choice is no longer available.'):
    if not condition:
        raise RuleError(message)


def rng(game):
    # Persist a counter plus seed. Each random operation has a reproducible stream.
    random = Random(f"{game['seed']}:{game['rng']}")
    game['rng'] += 1
    return random


def new_game(players, fields, seed, game_length='short', *, tax_season=False, trophy_mode='celebration',
             long_projects=2, real_world_costs=False):
    require(1 <= len(players) <= 4 and all(
        name.strip() and character in CHARACTERS for name, character in players
    ), 'Give each player a name and a character.')
    require(game_length in GAME_LENGTHS, 'Choose Short Game or Long Game.')
    minimum = 4 if game_length == 'short' else 1
    require(minimum <= len(fields) <= 4 and len(fields) == len(set(fields)) and all(f in FIELDS for f in fields),
            'Choose exactly four Big Projects.' if minimum == 4 else 'Choose one to four industries.')
    require(game_length == 'short' or long_projects in (2, 3, 4), 'Choose 2, 3, or 4 projects per industry.')
    require(trophy_mode in ('celebration', 'competitive'), 'Choose a trophy mode.')
    game = dict(version=8, revision=0, seed=seed, rng=0, fields=fields, start=time(), retired=[],
                game_length=game_length, project_target=1 if game_length == 'short' else long_projects,
                tax_season=tax_season, trophy_mode='competitive' if real_world_costs else trophy_mode, used_actions=[],
                real_world_costs=real_world_costs,
                players=[dict(name=n.strip(), character=c, hand=[], position=0, coins=0, offers=0, counters=0)
                         for n, c in players], cards={}, piles={f: [] for f in [*fields, GENERAL]},
                projects={}, missing={}, phase='roll', actions=0, turn=1, round=1, die=None, queue=[],
                prompt=None, deck=list(range(len(EVENTS))), discard=[], event=None, history=[],
                metrics={'ineligible': 0})
    for field in fields:
        skills = FIELDS[field][1:]
        target = projects_per_industry(game)
        if target == 1:
            specialized = [skill for skill in skills for _ in range(2)]
            general_copies = 4
        else:
            # Deal from a fixed base set plus one spare of every specialized skill.
            copies, extra = divmod(2 * target, len(skills))
            specialized = list(skills) * (copies + 1) + list(skills[:extra])
            general_copies = target + 1
        general = [skill for skill in GENERAL_TYPES for _ in range(general_copies)]
        for pile, cards in ((field, specialized), (GENERAL, general)):
            for skill in cards:
                card = str(len(game['cards']))
                game['cards'][card] = {'skill': skill, 'pile': pile}
                game['piles'][pile].append(card)
    cards = list(game['cards'])
    rng(game).shuffle(cards)
    for player in game['players']:
        for _ in range(2):
            card = cards.pop()
            game['piles'][game['cards'][card]['pile']].remove(card)
            player['hand'].append(card)
    rng(game).shuffle(game['deck'])
    game['active'] = game['first'] = rng(game).randrange(len(players))
    log(game, f"{name(game, game['active'])} goes first.")
    return game


def name(game, player):
    if player == economy.BANK:
        return 'Bank'
    return game['players'][player]['name']


def board_square(game, position):
    if game.get('real_world_costs') and position in (5, 24):
        return 'Life Event Card'
    return BOARD[position]


def skill(game, card):
    return game['cards'][card]['skill']


def hand(game, player):
    return game['players'][player]['hand']


def log(game, message, kind='info'):
    if game['event']:
        message = f"{game['event']['title']} · {message}"
    game['history'].append(dict(turn=game['turn'], text=message, kind=kind))


def return_card(game, card):
    pile = game['cards'][card]['pile']
    destination = game['retired'] if game['version'] >= 7 and field_complete(game, pile) else game['piles'][pile]
    destination.append(card)


def projects_per_industry(game):
    return game.get('project_target', GAME_LENGTHS[game.get('game_length', 'short')])


def field_complete(game, field):
    return field in game['fields'] and all(
        all(game['projects'].get(f'{field}|{number}', [None]))
        for number in range(1, projects_per_industry(game) + 1)
    )


def retire_field_skills(game, field):
    if not field_complete(game, field):
        return
    pile = game['piles'][field]
    retired = pile.copy()
    pile.clear()
    for player in game['players']:
        unused = [card for card in player['hand'] if game['cards'][card]['pile'] == field]
        for card in unused:
            player['hand'].remove(card)
        retired.extend(unused)
    if retired:
        game['retired'].extend(retired)
        log(game, f'{field} is complete. {len(retired)} unused {field} skills are out of play.')


def order(game, players):
    return sorted(players, key=lambda p: (p - game['active']) % len(game['players']))


def active_players(game):
    return [p for p, person in enumerate(game['players']) if not person.get('left')]


def next_seat(game, player):
    count = len(game['players'])
    return min(active_players(game), key=lambda p: (p - player - 1) % count)


def owners(slots):
    return {slot['owner'] for slot in slots if slot and slot['owner'] != economy.BANK}


def project_name(key):
    field, number = key.split('|')
    return f'{field} · Project {number}'


def removable(game, player, field=None, exact=None):
    committed = [
        (slot['card'], key, i) for key, slots in game['projects'].items()
        if field is None or key.split('|')[0] == field
        for i, slot in enumerate(slots)
        if slot and slot['contributor'] == player and not all(slots)
        and (exact is None or skill(game, slot['card']) == exact)
    ]
    free = [(c, None, None) for c in hand(game, player) if exact is None or skill(game, c) == exact]
    return (committed or free) if field else committed + free


def lose(game, player, choices):
    card, key, index = rng(game).choice(choices)
    if key:
        slot = game['projects'][key][index]
        game['projects'][key][index] = None
        game['missing'].setdefault(key, []).append(index)
        detail = f" from {project_name(key)}. {name(game, slot['owner'])} lost its star."
    else:
        hand(game, player).remove(card)
        detail = '.'
    return_card(game, card)
    log(game, f'{name(game, player)} lost {skill(game, card)} (card {int(card) + 1}){detail}', 'loss')


def event_options(game, kind):
    p = game['active']
    total = sum(map(len, game['piles'].values()))
    if kind in REPAIR_EVENTS:
        field, _ = REPAIR_EVENTS[kind]
        stars = Counter(slot['owner'] for key, slots in game['projects'].items()
                        if key.split('|')[0] == field and all(slots) for slot in slots
                        if slot['owner'] != economy.BANK)
        return {player: count for player, count in stars.items() if game['players'][player]['coins']}
    if kind in ('mine', 'yours'):
        return [key for key, slots in game['projects'].items()
                if p in owners(slots) and len(owners(slots)) > 1]
    if kind.startswith('field'):
        options = {}
        for field in game['fields']:
            people = set().union(*(owners(slots) for key, slots in game['projects'].items()
                                   if key.split('|')[0] == field))
            if people and (total >= len(people) if kind.endswith('gain')
                           else all(removable(game, target, field=field) for target in people)):
                options[field] = order(game, people)
        return options
    if kind.startswith('skill'):
        options = {}
        for exact in sorted({card['skill'] for card in game['cards'].values()}):
            if kind.endswith('gain'):
                people = {p for p in active_players(game)
                          if any(skill(game, c) == exact for c in hand(game, p))}
                people.update(slot['contributor'] for slots in game['projects'].values()
                              for slot in slots if slot and skill(game, slot['card']) == exact)
                people.intersection_update(active_players(game))
                if people and total >= len(people):
                    options[exact] = order(game, people)
            else:
                people = [p for p in active_players(game) if removable(game, p, exact=exact)]
                if people:
                    options[exact] = order(game, people)
        return options
    return {'lucky': total > 0, 'surprise': total >= 2,
            'oops': bool(hand(game, p)), 'slow': True, 'extra_move': total > 0}[kind]


def transfer(game, key, giver, receiver):
    slots = game['projects'][key]
    before = [sum(slot is not None and slot['owner'] == p for slot in slots) for p in (giver, receiver)]
    for slot in slots:
        if slot and slot['owner'] == giver:
            star_finances.transfer(game, slot, receiver, 'Life Event transfer')
    log(game, f"{project_name(key)} · {name(game, giver)} gave {before[0]} ★ to "
        f"{name(game, receiver)}. {name(game, giver)} {before[0]} → 0 ★. "
        f"{name(game, receiver)} {before[1]} → {sum(before)} ★.", 'stars')


def prompt(game, title, options, detail='', *, actor=None):
    game['prompt'] = dict(title=title, options=options, detail=detail)
    if actor is not None:
        game['prompt']['actor'] = actor


def start_event(game, force=None):
    eligibility = {kind: event_options(game, kind) for kind in dict.fromkeys(EVENTS)}
    if force is not None:
        require(force in eligibility and eligibility[force], 'That Life Event has no eligible target.')
        if not any(EVENTS[i] == force for i in game['deck']):
            game['deck'] += game['discard']
            game['discard'] = []
    else:
        if not any(eligibility[EVENTS[i]] for i in game['deck']):
            game['deck'] += game['discard']
            game['discard'] = []
            rng(game).shuffle(game['deck'])
    for event_id in game['deck']:
        kind = EVENTS[event_id]
        if eligibility[kind] and (force is None or kind == force):
            break
        game['metrics']['ineligible'] += int(not eligibility[kind])
    game['deck'].remove(event_id)
    p = game['active']
    options = eligibility[kind]
    titles = {'lucky': 'Lucky You!', 'surprise': 'Special Surprise!', 'oops': 'Oops!',
              'slow': 'Slow Day!', 'extra_move': 'Bonus Draw!',
              'mine': "It’s All Mine!", 'yours': "Oops! It’s Not Mine!"}
    target = None
    affected = [p]
    if kind in REPAIR_EVENTS:
        _, title = REPAIR_EVENTS[kind]
        affected = order(game, options)
    elif isinstance(options, dict):
        target = rng(game).choice(list(options))
        affected = options[target]
        effect = 'Gets' if kind.endswith('gain') else 'Loses'
        subject = f'Every {target} Owner' if kind.startswith('field') else f'Everyone With {target}'
        title = f'{subject} {effect} a Skill!'
    else:
        title = titles[kind]
    game['event'] = dict(id=event_id, title=title, history_index=len(game['history']))
    log(game, f"{name(game, p)} drew a Life Event Card. "
        f"{'Affected' if kind not in ('mine', 'yours') else 'Drawer'} · "
        + ', '.join(name(game, player) for player in affected), 'event')
    game['queue'].insert(0, ['event_done'])
    if kind in REPAIR_EVENTS:
        field, _ = REPAIR_EVENTS[kind]
        for player in affected:
            person = game['players'][player]
            expense = min(person['coins'], options[player])
            person['coins'] -= expense
            for key, slots in game['projects'].items():
                if key.split('|')[0] == field and all(slots):
                    for slot in slots:
                        if slot['owner'] == player:
                            star_finances.record(game, slot, 'Repairs', -Fraction(expense, options[player]), title)
            log(game, f'{person["name"]} paid {expense} coins for repairs ({options[player]} stars).')
    elif kind in ('lucky', 'surprise', 'extra_move') or kind.endswith('gain'):
        game['queue'][0:0] = [['draw', player, 2 if kind == 'surprise' else 1,
                               f'The Life Event “{title}” gives you a skill.'] for player in affected]
    elif kind == 'slow':
        game['actions'] = 1
        log(game, f'{name(game, p)} has one action this turn.')
    elif kind == 'oops':
        lose(game, p, [(card, None, None) for card in hand(game, p)])
    elif kind.endswith('loss'):
        for player in affected:
            lose(game, player, removable(game, player, field=target if kind == 'field_loss' else None,
                                        exact=target if kind == 'skill_loss' else None))
    elif kind == 'mine':
        prompt(game, f'{name(game, p)}, choose whose stars to take', [
            [f'{project_name(key)} · {name(game, partner)}', ['transfer', key, partner, p]]
            for key in options for partner in sorted(owners(game['projects'][key]) - {p})
        ], title)
    else:
        key = rng(game).choice(options)
        partner = rng(game).choice(sorted(owners(game['projects'][key]) - {p}))
        transfer(game, key, p, partner)


def random_cards(game, count, excluded=None):
    cards = [card for pile, supply in game['piles'].items() if pile != excluded for card in supply]
    selected = rng(game).sample(cards, count)
    for card in selected:
        game['piles'][game['cards'][card]['pile']].remove(card)
    return selected


def draw_prompt(game, player, count, reason='You chose Draw.', *, paid=False):
    if sum(map(len, game['piles'].values())) < count:
        return
    if len(hand(game, player)) == CAP:
        options = [
            [card_label(game, card), ['make_room_random', player, count, card, paid]]
            for card in hand(game, player)
        ]
        if paid:
            options.append(['Cancel', ['skip']])
        prompt(game, f'{name(game, player)}, return one skill first', options,
               f'{reason} Your hand is full. Return one card before seeing your new skill.', actor=player)
    else:
        if paid:
            spend(game, 'draw')
        draw_cards(game, player, count)


def card_label(game, card):
    pile = game['cards'][card]['pile']
    icon = FIELDS[pile][0] if pile in FIELDS else ('🪙' if skill(game, card) == 'Money Skill' else '📋')
    return f'{icon} {skill(game, card)}' + (f' · {pile}' if pile in FIELDS else '')


def reveal(game, player, card):
    receive(game, player, card)
    if not game['event']:
        prompt(game, f'{name(game, player)} got a skill!', [['Continue', ['skip']]])
        game['prompt']['card'] = card_label(game, card)


def draw_cards(game, player, count):
    cards = random_cards(game, count)
    if count == 2:
        prompt(game, f'{name(game, player)}, keep one skill', [
            [card_label(game, card), ['keep', player, card, other]]
            for card, other in (cards, cards[::-1])
        ], 'Special Surprise!', actor=player)
        return
    reveal(game, player, cards[0])


def receive(game, player, card):
    hand(game, player).append(card)
    log(game, f'{name(game, player)} drew {skill(game, card)} (card {int(card) + 1}).', 'draw')


def exchange_options(game, player, different):
    return [[f'Return {card_label(game, card)}', ['exchange', player, card, excluded]]
            for card in hand(game, player)
            for excluded in [game['cards'][card]['pile'] if different else None]
            if any(cards for pile, cards in game['piles'].items() if pile != excluded)]


def trade_options(game, player, gifts):
    options = []
    for target, person in enumerate(game['players']):
        if target == player or person.get('left'):
            continue
        if hand(game, player) or (gifts and can_buy_skill(game, player)):
            for card in person['hand']:
                options.append([f"{person['name']} · {card_label(game, card)}", ['request_skill', card]])
            if gifts and hand(game, player) and len(person['hand']) < CAP:
                options.append([f"Give a skill to {person['name']}", ['gift_target', target]])
    if gifts and game['players'][player]['coins'] > 0:
        for key, slots in game['projects'].items():
            if all(slots):
                for slot in slots:
                    seller = slot['owner']
                    if seller != player and seller != economy.BANK:
                        item = [key, slot['card']]
                        options.append([f'Buy a share · {deal_item(game, "star", item)} · {name(game, seller)}',
                                        ['price_skill_or_star', player, seller, 'star', item]])
                for seller in sorted(owners(slots) - {player}):
                    cards = [slot['card'] for slot in slots if slot['owner'] == seller]
                    options.append([f'Buy out an owner · {project_name(key)} · {name(game, seller)} · {len(cards)} ★',
                                    ['buyout_menu', player, seller, 'stake', [key, cards]]])
    if gifts and game.get('real_world_costs'):
        options.extend(economy.loan_choices(game, player))
    return options


def request_skill(game, card):
    player = game['active']
    target = next((p for p in order(game, range(len(game['players'])))
                   if p != player and card in hand(game, p)), None)
    forced = game['phase'] == 'landing'
    require(target is not None and (hand(game, player) or not forced and can_buy_skill(game, player)),
            'Choose a skill another player has.')
    options = [
        [card_label(game, offer), ['consent', player, target, offer, card]]
        for offer in hand(game, player)
    ]
    if not forced:
        if can_buy_skill(game, player):
            options.append(['Offer coins', ['price_skill_or_star', player, target, 'skill', card]])
        options.append(['Cancel', ['skip']])
    detail = f'You want {card_label(game, card)} from {name(game, target)}.'
    if forced:
        detail += ' You landed on Swap Skills. Choose a card to give for the swap.'
    prompt(game, f'{name(game, player)}, what will you offer?', options, detail)


def trade_prompt(game, free=False):
    p = game['active']
    options = trade_options(game, p, not free)
    if options:
        if not free:
            options.append(['Cancel', ['skip']])
        prompt(game, f'{name(game, p)}, choose a skill or star', options,
               'Swap Skills · Choose a card to take. The board swap is mandatory.'
               if free else 'Choose a skill from another player or buy a star in a project you share.')


def build_options(game, player):
    return [['Build with ' + ' + '.join(skill(game, card) for _, card in placements),
             ['build_do', key, placements]]
            for key in project_keys(game) for placements in build_sets(game, key, player)]


def build_sets(game, key, player, partner=None, required=None):
    field = key.split('|')[0]
    people = [player] if partner is None else [player, partner]
    card_owner = {card: p for p in people for card in hand(game, p)}
    eligible = [
        list({(owner, skill(game, card), card == required): card
              for card, owner in reversed(list(card_owner.items()))
              if fits(game, field, i, card)}.values())
        if i >= 2 else [card for card in card_owner if fits(game, field, i, card)]
        for i in (0, 2, 3)
    ]
    seen = set()
    for pair, money, management in product(combinations(eligible[0], 2), eligible[1], eligible[2]):
        if skill(game, pair[0]) == skill(game, pair[1]):
            continue
        cards = [*pair, money, management]
        if (required is not None and required not in cards) or {card_owner[card] for card in cards} != set(people):
            continue
        if partner is not None:
            pair = sorted(pair, key=lambda card: (card_owner[card] != player, skill(game, card)))
            cards = [*pair, money, management]
        signature = tuple(sorted((card_owner[card], skill(game, card)) for card in cards))
        if signature not in seen:
            seen.add(signature)
            yield list(enumerate(cards))


def build_partners(game, key, player):
    return [partner for partner in range(len(game['players'])) if partner != player
            and next(build_sets(game, key, player, partner), None) is not None]


def contribution_label(game, cards, player):
    contributed = [skill(game, card) for card in cards if card in hand(game, player)]
    return f'{name(game, player)}: {", ".join(contributed)} ({len(contributed)} ★ · {len(contributed) * 25}%)'


def build_counter_sets(game, key, initial, partner):
    player = game['active']
    original_count = sum(card in hand(game, partner) for _, card in initial)
    return [placements for placements in build_sets(game, key, player, partner)
            if sum(card in hand(game, partner) for _, card in placements) != original_count]


def show_build_offer(game, key, placements, partner):
    label = describe_build(game, game['active'], partner, key, placements)
    options = [['Accept', ['build_do', key, placements, partner]]]
    if build_counter_sets(game, key, placements, partner):
        options.append(['Counteroffer', ['build_counter', key, placements, partner]])
    else:
        label += ' · Your hands can only build this project with this split.'
    options.append(['Decline', ['build_decline', key, partner]])
    prompt(game, f'{name(game, partner)}, build {project_name(key)} together?', options, label, actor=partner)


def requirements(field):
    return [f'{field} skill', f'A different {field} skill', *GENERAL_TYPES]


def project_keys(game):
    for field in game['fields']:
        for number in range(1, projects_per_industry(game) + 1):
            key = f'{field}|{number}'
            if number > 1 and not all(game['projects'].get(f'{field}|{number - 1}', [None])):
                continue
            if key not in game['projects']:
                yield key


def build_requirements(game, key):
    field = key.split('|')[0]
    cards = hand(game, game['active'])
    rows = []
    for label, indices in [(f'2 different {field} skills', (0, 1)),
                           (GENERAL_TYPES[0], (2,)), (GENERAL_TYPES[1], (3,))]:
        matching = list(dict.fromkeys(skill(game, card) for card in cards
                                      if fits(game, field, indices[0], card)))
        rows.append(dict(label=label, matching=matching, needed=max(0, len(indices) - len(matching))))
    return rows


def fits(game, field, index, card):
    info = game['cards'][card]
    if index < 2:
        return info['pile'] == field
    return info['pile'] == GENERAL and info['skill'] == GENERAL_TYPES[index - 2]


def finish_if_complete(game):
    target = projects_per_industry(game)
    finished = Counter(key.split('|')[0] for key, slots in game['projects'].items() if all(slots))
    if all(finished[field] >= target for field in game['fields']):
        if game['phase'] == 'actions' and tax_due(game):
            show_tax_card(game, collect_tax(game), 'finish_after_tax')
        else:
            finish_game(game)


def finish_game(game):
    game.update(phase='finished', finished_at=time())
    log(game, 'All required projects are finished!', 'stars')


DEAL_ACTIONS = {
    'price_skill_or_star', 'send_purchase', 'purchase_counter_price', 'send_counter_price',
    'purchase_do', 'purchase_build', 'send_purchase_build', 'purchase_build_do',
    'buyout_menu', 'ask_buyout_price', 'draft_buyout_quote', 'send_buyout_quote',
    'draft_buyer_counter', 'send_buyer_counter', 'decline_purchase',
}


def can_buy_skill(game, player):
    return game['players'][player]['coins'] > 0 and len(hand(game, player)) < CAP


def deal_item(game, kind, item):
    if kind == 'skill':
        return card_label(game, item)
    if isinstance(item, str):
        return f'one star in {project_name(item)}'
    key, card = item
    if kind == 'stake':
        return f'{len(card)} stars in {project_name(key)}'
    return f'{skill(game, card)} star in {project_name(key)}'


def sale_stake(game, seller, item):
    key, cards = item
    slots = game['projects'].get(key)
    owned = [slot for slot in slots if slot['owner'] == seller] if slots and all(slots) else []
    require(owned and [slot['card'] for slot in owned] == cards, 'That ownership stake is no longer available.')
    return owned


def remember_offer(game, buyer, seller, kind, item, price):
    if not game['players'][buyer].get('computer'):
        return
    key = repr([buyer, seller, kind, item])
    debt = economy.balances(game, seller)[0]
    game.setdefault('rejected_offers', {})[key] = dict(price=price, cash=game['players'][seller]['coins'], debt=debt)


def sale_star(game, seller, item):
    key, card = (item, None) if isinstance(item, str) else item
    slots = game['projects'].get(key)
    slot = next((slot for slot in slots if slot['owner'] == seller
                 and (card is None or slot['card'] == card)), None) if slots and all(slots) else None
    require(slot is not None, 'That star is no longer available.')
    return key, slot


def offer_price(game, title, action, args, detail, maximum=None, *, actor=None):
    prompt(game, title, [['Send offer', [action, *args]], ['Cancel', ['skip']]], detail, actor=actor)
    game['prompt']['price'] = {'maximum': maximum}


def record_initial_offer(game, player):
    person = game['players'][player]
    person['offers'] = person.get('offers', 0) + 1


def deal_option(game, action, args, price):
    buyer, seller, kind, item, *extra = args
    if kind == 'star':
        key, slot = sale_star(game, seller, item)
        item = [key, slot['card']]
        args = [buyer, seller, kind, item, *extra]
    if kind == 'stake':
        sale_stake(game, seller, item)
        require(buyer != seller)
    people = [name(game, buyer), name(game, seller)]
    item_name = deal_item(game, kind, item)
    base = args[:4]
    if action == 'buyout_menu':
        prompt(game, f'{people[0]}, buy out an owner?', [
            ['Make an offer', ['price_skill_or_star', *base]],
            ['Ask for a price', ['ask_buyout_price', *base]],
            ['Back', ['buyout_back']],
        ], f'{people[1]} · {item_name}', actor=buyer)
    elif action == 'ask_buyout_price':
        spend(game, 'trade')
        record_initial_offer(game, buyer)
        prompt(game, f'{people[1]}, name a price?', [
            ['Name a price', ['draft_buyout_quote', *base]],
            ['Decline', ['trade_decline', seller]],
        ], item_name, actor=seller)
    elif action in ('draft_buyout_quote', 'draft_buyer_counter'):
        actor = seller if action == 'draft_buyout_quote' else buyer
        target = 'send_buyout_quote' if action == 'draft_buyout_quote' else 'send_buyer_counter'
        offer_price(game, f'{name(game, actor)}, name your price', target, args, item_name,
                    game['players'][buyer]['coins'] if actor == buyer else None, actor=actor)
    elif action in ('send_buyout_quote', 'send_buyer_counter'):
        counter = action == 'send_buyer_counter'
        require(isinstance(price, int) and price > 0, 'Enter a price of at least 1 coin.')
        cash = game['players'][buyer]['coins']
        require(not counter or price <= cash, 'You do not have enough coins.')
        actor = seller if counter else buyer
        options = [['Decline', ['decline_purchase', *base, price, actor]]]
        if price <= cash:
            options.insert(0, ['Accept', ['purchase_do', *base, price]])
        if not counter and cash > 0:
            options.insert(-1, ['Counter with a price', ['draft_buyer_counter', *base, price]])
        if counter:
            game['players'][buyer]['counters'] += 1
        prompt(game, f'{name(game, actor)}, do you accept?', options,
               f'{name(game, buyer if counter else seller)} offers {price} coins for {item_name}.', actor=actor)
    elif action == 'decline_purchase':
        amount, actor = extra
        if actor == seller:
            remember_offer(game, buyer, seller, kind, item, amount)
        log(game, f'{name(game, actor)} declined the offer.', 'trade_declined')
    elif action == 'price_skill_or_star':
        coins = game['players'][buyer]['coins']
        offer_price(game, f'{people[0]}, offer coins', 'send_purchase', args,
                    f'Buy {item_name} from {people[1]}. You have {coins} coins.', coins)
    elif action == 'send_purchase':
        require(isinstance(price, int) and 1 <= price <= game['players'][buyer]['coins'],
                'Enter a price between 1 and the coins you have.')
        spend(game, 'trade')
        record_initial_offer(game, buyer)
        options = [['Accept', ['purchase_do', *args, price]],
                   ['Counter with a price', ['purchase_counter_price', *args, price]]]
        builds = list(purchase_build_sets(game, buyer, seller, item)) if kind == 'skill' else []
        if builds:
            options.append(['Counter with Build together', ['purchase_build', *args, price]])
        options.append(['Decline', ['decline_purchase', *base, price, seller]])
        prompt(game, f'{people[1]}, do you accept?', options,
               f'{people[0]} offers {price} coins for {item_name}.', actor=seller)
    elif action == 'purchase_counter_price':
        offer_price(game, f'{people[1]}, name your price', 'send_counter_price', args,
                    f'{people[0]} offered {extra[0]} coins for {item_name}.', actor=seller)
    elif action == 'send_counter_price':
        require(isinstance(price, int) and price > 0, 'Enter a price of at least 1 coin.')
        game['players'][seller]['counters'] += 1
        remember_offer(game, buyer, seller, kind, item, extra[0])
        coins = game['players'][buyer]['coins']
        options = [['Decline', ['trade_decline', buyer]]]
        if price <= coins:
            options.insert(0, ['Accept', ['purchase_do', *args[:4], price]])
        prompt(game, f'{people[0]}, accept the new price?', options,
               f'{people[1]} asks for {price} coins for {item_name}. You have {coins} coins.', actor=buyer)
    elif action == 'purchase_do':
        buy(game, buyer, seller, kind, item, extra[0])
    elif action == 'purchase_build':
        choices = []
        for key, placements in purchase_build_sets(game, buyer, seller, item):
            label = describe_build(game, buyer, seller, key, placements)
            choices.append([label, ['send_purchase_build', *args[:4], key, placements]])
        prompt(game, f'{people[1]}, choose a project to build together',
               choices + [['Cancel', ['skip']]], 'You will contribute the requested skill.', actor=seller)
    elif action == 'send_purchase_build':
        key, placements = extra
        game['players'][seller]['counters'] += 1
        prompt(game, f'{people[0]}, build together?', [
            ['Accept', ['purchase_build_do', *args]],
            ['Decline', ['trade_decline', buyer]],
        ], describe_build(game, buyer, seller, key, placements)
           + (' · Construction costs apply.' if game.get('real_world_costs') else ' · No coins change hands.'), actor=buyer)
    elif action == 'purchase_build_do':
        key, placements = extra
        require(item in hand(game, seller) and any(card == item for _, card in placements))
        complete_build(game, key, placements, seller, prepaid=True)
    if kind == 'star' and game['prompt']:
        game['prompt']['star_offer'] = item
    if kind == 'stake' and game['prompt']:
        game['prompt']['stake_offer'] = item


def describe_build(game, buyer, seller, key, placements):
    cards = [card for _, card in placements]
    return ' · '.join([project_name(key), *(contribution_label(game, cards, p) for p in (buyer, seller))])


def purchase_build_sets(game, buyer, seller, item):
    for key in project_keys(game):
        for placements in build_sets(game, key, buyer, seller, required=item):
            yield key, placements


def buy(game, buyer, seller, kind, item, amount):
    require(buyer != seller and 0 < amount <= game['players'][buyer]['coins'],
            'You do not have enough coins.')
    if kind == 'skill':
        require(item in hand(game, seller) and len(hand(game, buyer)) < CAP,
                'The skill must still be available and you need room in your hand.')
        hand(game, seller).remove(item)
        hand(game, buyer).append(item)
    elif kind == 'star':
        key, slot = sale_star(game, seller, item)
        item = [key, slot['card']]
        star_finances.transfer(game, slot, buyer, 'Star purchase', price=amount)
    else:
        slots = sale_stake(game, seller, item)
        for slot in slots:
            star_finances.transfer(game, slot, buyer, 'Star purchase', price=Fraction(amount, len(slots)))
    game['players'][buyer]['coins'] -= amount
    game['players'][seller]['coins'] += amount
    log(game, f'{name(game, buyer)} paid {name(game, seller)} {amount} coins for '
        f'{deal_item(game, kind, item)}.', 'trade')


def star_income_counts(game):
    stars = Counter(slot['owner'] for slots in game['projects'].values() if all(slots) for slot in slots)
    general_stars = Counter(slot['owner'] for slots in game['projects'].values() if all(slots)
                            for slot in slots if game['cards'][slot['card']]['pile'] == GENERAL)
    return stars, general_stars


def pay_players(game):
    stars, general_stars = star_income_counts(game)
    for slots in game['projects'].values():
        if all(slots):
            for slot in slots:
                star_finances.record(game, slot, 'Star income', star_finances.income_per_round(game, slot))
    game['payday'] = []
    for p, person in enumerate(game['players']):
        if person.get('left'):
            continue
        general = general_stars[p] + sum(game['cards'][card]['pile'] == GENERAL for card in person['hand'])
        amount = 1 + stars[p] + general
        person['coins'] += amount
        game['payday'].append({'name': person['name'], 'stars': stars[p], 'amount': amount, 'general': general})
        log(game, f"Payday: {person['name']} earned {amount} coins "
                  f"(1 for playing + {stars[p]} for stars + {general} for general skills).")


def tax_on_coins(coins):
    return (max(0, min(coins, 50) - 10) // 10
            + 2 * (max(0, min(coins, 100) - 50) // 10)
            + 3 * (max(0, coins - 100) // 10))


def collect_tax(game):
    if not game.get('tax_season'):
        return []
    rows = []
    for person in game['players']:
        amount = 0 if person.get('left') else tax_on_coins(person['coins'])
        person['coins'] -= amount
        rows.append({'name': person['name'], 'amount': amount})
        if amount:
            log(game, f'{person["name"]} paid {amount} coins in taxes.')
    return rows


def tax_due(game):
    return game.get('tax_season') and game['turn'] % 10 == 0


def show_tax_card(game, rows, next_action='skip'):
    actor = next((p for p in order(game, active_players(game)) if not game['players'][p].get('computer')),
                 game['active'])
    prompt(game, 'Tax Season', [['Continue', [next_action]]], actor=actor)
    game['prompt']['tax_rows'] = rows


def end_early(game):
    require(game['phase'] != 'finished')
    if game['prompt']:
        option = game['prompt']['options'][0][1]
        if option[0] == 'keep':
            for card in option[2:]:
                return_card(game, card)
    if game['event']:
        game['discard'].append(game['event']['id'])
    game.update(phase='finished', ended_early=True, finished_at=time(), prompt=None, event=None, queue=[])
    log(game, 'The players ended the game early.')


def apply_option(game, option, price=None, loan_terms=None):
    action, *args = option
    if action == 'skip':
        return
    if action == 'finish_after_tax':
        finish_game(game)
    elif action == 'buyout_back':
        trade_prompt(game)
    elif action.startswith('economy_'):
        economy.apply(game, action, args, price, loan_terms)
    elif action in DEAL_ACTIONS:
        deal_option(game, action, args, price)
    elif action == 'request_skill':
        request_skill(game, args[0])
    elif action == 'gift_target':
        target, = args
        player = game['active']
        prompt(game, f'Choose a skill to give to {name(game, target)}', [
            [card_label(game, card), ['consent', player, target, card, None]]
            for card in hand(game, player)
        ] + [['Cancel', ['skip']]])
    elif action == 'build_target':
        key, = args
        player = game['active']
        choices = [entry for entry in build_options(game, game['active']) if entry[1][1] == key]
        choices.extend([f'Build with {name(game, partner)}', ['build_partner', key, partner]]
                       for partner in build_partners(game, key, player))
        prompt(game, project_name(key), choices + [['Back to projects', ['build_list']], ['Close', ['skip']]])
        game['prompt']['project'] = key
    elif action == 'build_partner':
        key, partner = args
        player = game['active']
        choices = []
        for placements in build_sets(game, key, player, partner):
            cards = [card for _, card in placements]
            label = ' · '.join(contribution_label(game, cards, p) for p in (player, partner))
            choices.append([label, ['build_offer', key, placements, partner]])
        prompt(game, f'Choose how to build with {name(game, partner)}',
               choices + [['Back', ['build_target', key]]], project_name(key))
    elif action == 'build_offer':
        record_initial_offer(game, game['active'])
        show_build_offer(game, *args)
    elif action == 'build_offer_back':
        show_build_offer(game, *args)
    elif action == 'build_counter':
        key, initial, partner = args
        choices = [[describe_build(game, game['active'], partner, key, placements),
                    ['send_build_counter', key, placements, partner]]
                   for placements in build_counter_sets(game, key, initial, partner)]
        prompt(game, f'{name(game, partner)}, choose a different split',
               choices + [['Back', ['build_offer_back', *args]]], 'Each player gets one star per card contributed.', actor=partner)
    elif action == 'send_build_counter':
        key, placements, partner = args
        player = game['active']
        game['players'][partner]['counters'] += 1
        prompt(game, f'{name(game, player)}, accept this build counteroffer?', [
            ['Accept', ['build_counter_do', *args]], ['Decline', ['build_counter_decline', key, partner]],
        ], describe_build(game, player, partner, key, placements), actor=player)
    elif action == 'build_counter_do':
        complete_build(game, *args)
    elif action == 'build_counter_decline':
        key, partner = args
        log(game, f'{name(game, game["active"])} declined {name(game, partner)}’s counteroffer for {project_name(key)}.')
    elif action == 'build_decline':
        key, partner = args
        log(game, f'{name(game, partner)} declined to build {project_name(key)} together.')
    elif action == 'build_list':
        show_build_list(game)
    elif action == 'make_room_random':
        player, count, card, *paid = args
        if paid and paid[0]:
            spend(game, 'draw')
        hand(game, player).remove(card)
        return_card(game, card)
        log(game, f'{name(game, player)} returned {skill(game, card)} (card {int(card) + 1}) to make room.')
        draw_cards(game, player, count)
    elif action == 'keep':
        player, card, other = args
        return_card(game, other)
        log(game, f'{name(game, player)} returned {skill(game, other)} (card {int(other) + 1}).')
        receive(game, player, card)
    elif action == 'transfer':
        transfer(game, *args)
    elif action == 'exchange':
        player, card, excluded = args
        hand(game, player).remove(card)
        return_card(game, card)
        log(game, f'{name(game, player)} exchanged {skill(game, card)}.', 'trade')
        reveal(game, player, random_cards(game, 1, excluded)[0])
    elif action == 'consent':
        player, target, card, other = args
        if game['phase'] == 'landing':
            apply_option(game, ['trade_do', *args])
            return
        offer = f'{name(game, player)} offers {skill(game, card)}'
        if other is not None:
            offer += f' for {skill(game, other)}'
        spend(game, 'trade')
        if game['phase'] == 'actions':
            record_initial_offer(game, player)
            offer += ' · This offer uses one move.'
        prompt(game, f'{name(game, target)}, do you accept?', [
            ['Accept', ['trade_do', *args]], ['Decline', ['trade_decline', target]]
        ], offer, actor=target)
    elif action == 'trade_decline':
        log(game, f'{name(game, args[0])} declined the offer.', 'trade_declined')
    elif action == 'trade_do':
        player, target, card, other = args
        hand(game, player).remove(card)
        hand(game, target).append(card)
        detail = ''
        if other is not None:
            hand(game, target).remove(other)
            hand(game, player).append(other)
            detail = f' in exchange for {skill(game, other)}'
        log(game, f'{name(game, player)} gave {skill(game, card)} to {name(game, target)}{detail}.', 'trade')
    elif action == 'build_do':
        complete_build(game, *args)


def complete_build(game, key, placements, partner=None, *, prepaid=False, funded=False, loan_fees=None):
    player = game['active']
    field = key.split('|')[0]
    cards = [card for _, card in placements]
    people = [player] if partner is None else [player, partner]
    contributors = {card: p for p in people for card in hand(game, p)}
    require(game['phase'] == 'actions' and (prepaid or game['actions'] > 0) and key in project_keys(game)
            and partner != player
            and [i for i, _ in placements] == list(range(PROJECT_SIZE))
            and len(set(cards)) == PROJECT_SIZE
            and all(card in contributors and fits(game, field, i, card) for i, card in placements)
            and skill(game, cards[0]) != skill(game, cards[1])
            and {contributors[card] for card in cards} == set(people),
            'A project needs all four matching skills before it can be built.')
    if game.get('real_world_costs') and not funded:
        economy.start_build(game, key, placements, partner, prepaid, contributors)
        return
    for card in cards:
        hand(game, contributors[card]).remove(card)
    game['projects'][key] = [dict(card=card, contributor=contributors[card], owner=contributors[card])
                             for card in cards]
    contributed = Counter(contributors[card] for card in cards)
    for slot in game['projects'][key]:
        owner = slot['owner']
        star_finances.start(game, slot, 'Construction')
        if funded:
            cost = Fraction(10, PROJECT_SIZE) if partner is None else 2
            star_finances.record(game, slot, 'Building cost', -cost)
            fee = (loan_fees or {}).get(owner, 0)
            star_finances.record(game, slot, 'Share of loan fee', -Fraction(fee, contributed[owner]))
    builders = ' and '.join(name(game, p) for p in people)
    log(game, f'{builders} built {project_name(key)} with '
        + ' + '.join(skill(game, card) for card in cards), 'project')
    if partner is not None:
        log(game, f'{builders} built {project_name(key)} together.', 'shared')
    retire_field_skills(game, field)
    if not prepaid:
        spend(game, 'build')
    finish_if_complete(game)


def spend(game, action):
    if game['phase'] == 'actions':
        used = game.setdefault('used_actions', [])
        require(game['actions'] > 0 and action not in used, 'You already used this action this turn.')
        used.append(action)
        game['actions'] -= 1


def resolve_square(game, square):
    p = game['active']
    if square == 'Get a Skill':
        draw_prompt(game, p, 1, 'You landed on Get a Skill.')
    elif square == 'Lose a Skill':
        if hand(game, p):
            lose(game, p, [(card, None, None) for card in hand(game, p)])
        else:
            log(game, f'{name(game, p)} has no free skills to lose.')
    elif square == 'Swap Skills':
        trade_prompt(game, True)
        if not game['prompt']:
            log(game, 'No swap is available.')
    elif square == 'Change Plans':
        options = exchange_options(game, p, True)
        if options:
            prompt(game, f'{name(game, p)}, change plans?', options + [['Skip', ['skip']]],
                   'You landed on Change Plans. Return one card to draw from a different group.')
        else:
            log(game, 'No exchange is available.')
    elif square == 'Life Event Card':
        start_event(game)


def advance(game):
    while not game['prompt'] and game['queue']:
        entry, *args = game['queue'].pop(0)
        if entry == 'draw':
            draw_prompt(game, *args)
        elif entry == 'move':
            move_after_roll(game)
        elif entry == 'square':
            resolve_square(game, *args)
        elif entry == 'event_done':
            event = game['event']
            changes = [
                row['text'].removeprefix(event['title'] + ' · ')
                for row in game['history'][event['history_index']:]
            ]
            prompt(game, event['title'], [['Continue', ['skip']]])
            game['prompt']['changes'] = changes
            game['queue'].insert(0, ['event_close'])
        elif entry == 'event_close':
            game['discard'].append(game['event']['id'])
            game['event'] = None
        elif entry == 'actions':
            game['phase'] = 'actions'


def roll(game, die=None):
    die = rng(game).randint(1, 6) if die is None else die
    require(1 <= die <= 6)
    game.update(die=die, phase='dice', actions=ACTIONS, switched=False, used_actions=[])
    game['queue'].append(['move'])


def move_after_roll(game):
    p = game['active']
    person = game['players'][p]
    die = game['die']
    origin = person['position']
    destination = origin + die
    person['position'] = destination % 36
    game['movement'] = [position % 36 for position in range(origin, destination + 1)]
    square = board_square(game, person['position'])
    log(game, f'{name(game, p)} rolled {die} and landed on {square}.', 'roll')
    if destination >= 36:
        log(game, f'{name(game, p)} passed START and earned a skill.')
        game['queue'].append(['draw', p, 1, 'You completed a lap and earned a bonus skill.'])
    game['queue'].extend([['square', square], ['actions']])


def controls(game):
    keys = ('roll', 'draw', 'build', 'trade', 'pass')
    if game['phase'] == 'finished':
        return dict.fromkeys(keys, 'The game is finished.')
    if game['prompt']:
        return dict.fromkeys(keys, 'Finish the choice first.')
    if game['phase'] == 'roll':
        return {key: '' if key == 'roll' else 'Roll first.' for key in keys}
    if game['phase'] != 'actions':
        return dict.fromkeys(keys, 'Finish the board square first.')
    p = game['active']
    result = {'roll': 'You already rolled.', 'pass': ''}
    legal = {
        'draw': (any(game['piles'].values()), 'All piles are empty.'),
        'build': (any(project_keys(game)), 'All projects are built.'),
        'trade': (trade_options(game, p, True), 'No trade is available.'),
    }
    for action, (available, message) in legal.items():
        if not game['actions']:
            result[action] = 'No actions left.'
        elif action in game.get('used_actions', []):
            result[action] = 'You already used this action this turn.'
        else:
            result[action] = '' if available else message
    return result


def command(game, action, index=None, card=None, price=None, loan_terms=None):
    if action == 'toggle_learning':
        require(game['phase'] != 'finished' and not game['prompt'])
        player = game['players'][game['active']]
        player['learning'] = not player.get('learning', False)
        return
    if action == 'dice_continue':
        require(game['phase'] == 'dice')
        game['phase'] = 'landing'
    elif action == 'request_skill':
        reason = controls(game)['trade']
        require(not reason, reason)
        request_skill(game, card)
    elif action == 'choose':
        require(game['prompt'] is not None)
        previous = game['prompt']
        options = previous['options']
        require(index is not None and 0 <= index < len(options))
        option = options[index][1]
        game['prompt'] = None
        apply_option(game, option, price, loan_terms)
        if game['prompt'] and option[0] in ('request_skill', 'gift_target', 'price_skill_or_star',
                                             'draft_buyout_quote', 'draft_buyer_counter'):
            game['prompt']['back'] = previous
    elif action == 'choice_back':
        require(game['prompt'] and game['prompt'].get('back'))
        game['prompt'] = game['prompt']['back']
    else:
        available = controls(game)
        require(action in available and not available[action], available.get(action, 'Unknown action.'))
        p = game['active']
        if action == 'roll':
            game.pop('payday', None)
            roll(game)
            game['phase'] = 'landing'
        elif action == 'draw':
            draw_prompt(game, p, 1, paid=True)
        elif action == 'build':
            show_build_list(game)
        elif action == 'trade':
            trade_prompt(game)
        elif action == 'pass':
            log(game, f'{name(game, p)} passed.')
            game['actions'] = 0
    advance(game)
    economy.advance(game)
    advance_turn_if_needed(game)
    economy.advance(game)


def learning_options(game, available):
    pending = game['prompt']
    actor = pending.get('actor', game['active']) if pending else game['active']
    if not game['players'][actor].get('learning'):
        return {}
    if game['prompt']:
        actions = [option[0] for _, option in pending['options']]
        return {'prompt': actions[0], 'prompt_actions': actions}
    if game['phase'] != 'actions':
        return {'phase': game['phase']}
    player = game['active']
    ready = list(dict.fromkeys(option[1] for _, option in build_options(game, player))) if not available['build'] else []
    shared = [key for key in project_keys(game)
              if build_partners(game, key, player)] if not available['build'] else []
    return {'phase': 'actions', 'draw': not available['draw'], 'trade': not available['trade'],
            'build': not available['build'], 'ready': [project_name(key) for key in ready],
            'shared': [project_name(key) for key in shared]}


def advance_turn_if_needed(game):
    if game['phase'] == 'actions' and not game['prompt']:
        available = controls(game)
        player = game['active']
        can_build = not available['build'] and (build_options(game, player)
                    or any(build_partners(game, key, player) for key in project_keys(game)))
        no_moves = game['actions'] > 0 and available['draw'] and available['trade'] and not can_build
        if no_moves or not game['actions']:
            if no_moves:
                game['metrics']['no_moves'] = game['metrics'].get('no_moves', 0) + 1
            next_player = next_seat(game, game['active'])
            if tax_due(game):
                show_tax_card(game, collect_tax(game))
            if next_player == game['first']:
                pay_players(game)
            game.update(active=next_player, turn=game['turn'] + 1,
                        round=game['round'] + int(next_player == game['first']),
                        phase='roll', actions=0, die=None, movement=[], switched=True, used_actions=[])
            log(game, f'{name(game, next_player)} takes a turn.')


def show_build_list(game):
    choices = [[project_name(key), ['build_target', key]] for key in project_keys(game)]
    prompt(game, f'{name(game, game["active"])}, what are you building?',
           choices + [['Cancel', ['skip']]])


def scores(game):
    result = []
    for p in range(len(game['players'])):
        owner = team = builder = 0
        explored_skills, explored_fields = set(), set()
        for key, slots in game['projects'].items():
            if not all(slots):
                continue
            owner += sum(slot['owner'] == p for slot in slots)
            own = [slot for slot in slots if slot['contributor'] == p]
            if own:
                team += int(len(own) < PROJECT_SIZE)
                builder += len(own) + 2
                explored_fields.add(key.split('|')[0])
                explored_skills.update(skill(game, slot['card']) for slot in own)
        result.append([owner, team, len(explored_skills) + len(explored_fields), builder])
    return result


def award_results(game):
    raw = scores(game)
    prizes = [*AWARDS, 'Most Coins at the End', 'Best Negotiator']
    stars, general_stars = star_income_counts(game)
    totals, finances = [], []
    for p, ((_, builds, explorer, builder), person) in enumerate(zip(raw, game['players'])):
        owed, receivable = economy.balances(game, p)
        net_cash = person['coins'] + receivable - owed
        star_value = PROPERTY_VALUE_ROUNDS * (stars[p] + general_stars[p])
        totals.append([net_cash + star_value, builds + person.get('offers', 0), explorer,
                       builder, net_cash, person['counters']])
        finances.append(dict(cash=person['coins'], stars=star_value, owed=owed, receivable=receivable))
    if game.get('real_world_costs'):
        prizes.append('Best Risk Taker')
        for total, person in zip(totals, game['players']):
            total.append(len(set(person.get('repaid_projects', []))))
    best = [max(column) for column in zip(*totals)]
    has_finances = any(any(row.values()) for row in finances)
    celebration = game.get('trophy_mode') == 'celebration' and not game.get('real_world_costs')
    exclusive = {}
    if celebration:
        for category, prize in enumerate(prizes):
            candidates = [p for p, values in enumerate(totals) if p not in exclusive and values[category] > 0]
            if candidates:
                exclusive[max(candidates, key=lambda p: totals[p][category])] = prize
    results = []
    for p, values in enumerate(raw):
        projects = []
        for key, slots in game['projects'].items():
            if not all(slots):
                continue
            stars = sum(slot['owner'] == p for slot in slots)
            skills = [skill(game, slot['card']) for slot in slots if slot['contributor'] == p]
            if stars or skills:
                projects.append(dict(name=project_name(key), stars=stars, percent=stars * 100 // PROJECT_SIZE,
                                     skills=skills))
        awards = [prize for i, prize in enumerate(prizes)
                  if totals[p][i] == best[i] and (best[i] > 0 or i == 0 and has_finances)]
        if celebration:
            awards = [exclusive[p]] if p in exclusive else []
        if len(raw) == 1 and not game.get('real_world_costs'):
            awards = ['Project champion'] if not game.get('ended_early') else []
        ranks = [1 + sum(other[i] > score for other in totals) for i, score in enumerate(totals[p])]
        results.append(dict(name=name(game, p), awards=awards, scores=totals[p], projects=projects, ranks=ranks,
                            offers=game['players'][p].get('offers', 0), shared_builds=values[1],
                            finances=finances[p], value_rounds=PROPERTY_VALUE_ROUNDS))
    return results


def playtest_metrics(game):
    counts = Counter(row['kind'] for row in game['history'])
    return {
        'Turns': game['turn'],
        'Minutes elapsed': round((game.get('finished_at', time()) - game['start']) / 60, 1),
        'Skills drawn': counts['draw'],
        'Trades and gifts': counts['trade'],
        'Projects built together': counts['shared'],
        'Big Projects completed': counts['project'],
        'Life Event Cards': counts['event'],
        'Ineligible Life Event checks': game['metrics']['ineligible'],
        'Ownership transfers': counts['stars'] - int(game['phase'] == 'finished'),
        'Turns ended with no legal action': game['metrics'].get('no_moves', 0),
    }


def validate(game):
    located = [*game['retired'], *(card for cards in game['piles'].values() for card in cards)]
    assert all(field_complete(game, game['cards'][card]['pile']) for card in game['retired'])
    for p in range(len(game['players'])):
        assert len(hand(game, p)) <= CAP
        assert game['players'][p]['coins'] >= 0
        located.extend(hand(game, p))
    for key, slots in game['projects'].items():
        field = key.split('|')[0]
        assert len(slots) == PROJECT_SIZE
        for i, slot in enumerate(slots):
            if slot:
                card = slot['card']
                assert fits(game, field, i, card)
                assert 0 <= slot['contributor'] < len(game['players'])
                assert slot['owner'] == economy.BANK or 0 <= slot['owner'] < len(game['players'])
                located.append(card)
    if game['prompt']:
        option = game['prompt']['options'][0][1]
        if option[0] == 'keep':
            located.extend(option[2:])
    assert sorted(located) == sorted(game['cards'])
    if game.get('real_world_costs'):
        for loan in game.get('loans', []):
            assert loan['borrower'] in active_players(game)
            assert loan['lender'] == economy.BANK or loan['lender'] in active_players(game)
            assert loan['remaining'] > 0 and sum(amount * count for amount, count in economy.schedule_for(loan)) == loan['remaining']
        assert all(economy.find_slot(game, star)['owner'] == economy.BANK for star in game.get('bank_stars', []))
    event_ids = game['deck'] + game['discard'] + ([game['event']['id']] if game['event'] else [])
    assert sorted(event_ids) == list(range(len(EVENTS)))
