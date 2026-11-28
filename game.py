"""Server-independent PostStori rules. State consists only of JSON values."""
from collections import Counter
from fractions import Fraction
from itertools import combinations, permutations, product
from random import Random
from time import time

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
    'Change Plans': (12, 25), 'Life Event Card': (9, 27),
}
ICONS = {'Start': '🏁', 'Get a Skill': '＋', 'Lose a Skill': '−', 'Swap Skills': '⇄',
         'Change Plans': '↻', 'Life Event Card': '⚡', 'Neutral': ''}
BOARD = [next((label for label, cells in SQUARES.items() if i in cells), 'Neutral') for i in range(36)]
EVENTS = ('lucky', 'surprise', 'oops', 'slow', 'field_gain', 'field_gain', 'field_loss',
          'field_loss', 'skill_gain', 'skill_gain', 'skill_loss', 'skill_loss', 'mine', 'yours', 'extra_move')
AWARDS = ('Biggest Owner', 'Best Team Player', 'Skill Explorer', 'Best Builder')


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


def new_game(players, fields, seed, game_length='short'):
    require(1 <= len(players) <= 4 and all(
        name.strip() and character in CHARACTERS for name, character in players
    ), 'Give each player a name and a character.')
    require(len(fields) == len(set(fields)) == 4 and all(f in FIELDS for f in fields),
            'Choose exactly four Big Projects.')
    require(game_length in GAME_LENGTHS, 'Choose Short Game or Full Game.')
    game = dict(version=4, revision=0, seed=seed, rng=0, fields=fields, start=time(),
                game_length=game_length,
                players=[dict(name=n.strip(), character=c, hand=[], position=0)
                         for n, c in players], cards={}, piles={f: [] for f in [*fields, GENERAL]},
                projects={}, missing={}, phase='roll', actions=0, turn=1, round=1, die=None, queue=[],
                prompt=None, deck=list(range(len(EVENTS))), discard=[], event=None, history=[],
                metrics={'ineligible': 0})
    for field in fields:
        for pile, skills, copies in ((field, FIELDS[field][1:], 2), (GENERAL, GENERAL_TYPES, 4)):
            for skill in skills:
                for _ in range(copies):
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
    return game['players'][player]['name']


def skill(game, card):
    return game['cards'][card]['skill']


def hand(game, player):
    return game['players'][player]['hand']


def log(game, message, kind='info'):
    if game['event']:
        message = f"{game['event']['title']} · {message}"
    game['history'].append(dict(turn=game['turn'], text=message, kind=kind))


def return_card(game, card):
    game['piles'][game['cards'][card]['pile']].append(card)


def order(game, players):
    return sorted(players, key=lambda p: (p - game['active']) % len(game['players']))


def owners(slots):
    return {slot['owner'] for slot in slots if slot}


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
    if kind in ('mine', 'yours'):
        return [key for key, slots in game['projects'].items() if p in owners(slots) and len(owners(slots)) > 1]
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
                people = {p for p in range(len(game['players']))
                          if any(skill(game, c) == exact for c in hand(game, p))}
                people.update(slot['contributor'] for slots in game['projects'].values()
                              for slot in slots if slot and skill(game, slot['card']) == exact)
                if people and total >= len(people):
                    options[exact] = order(game, people)
            else:
                people = [p for p in range(len(game['players'])) if removable(game, p, exact=exact)]
                if people:
                    options[exact] = order(game, people)
        return options
    return {'lucky': total > 0, 'surprise': total >= 2,
            'oops': bool(hand(game, p)), 'slow': True, 'extra_move': True}[kind]


def transfer(game, key, giver, receiver):
    slots = game['projects'][key]
    before = [sum(slot is not None and slot['owner'] == p for slot in slots) for p in (giver, receiver)]
    for slot in slots:
        if slot and slot['owner'] == giver:
            slot['owner'] = receiver
    log(game, f"{project_name(key)} · {name(game, giver)} gave {before[0]} ★ to "
        f"{name(game, receiver)}. {name(game, giver)} {before[0]} → 0 ★. "
        f"{name(game, receiver)} {before[1]} → {sum(before)} ★.", 'stars')


def prompt(game, title, options, detail=''):
    game['prompt'] = dict(title=title, options=options, detail=detail)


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
              'slow': 'Slow Day!', 'extra_move': 'Extra Move!',
              'mine': "It’s All Mine!", 'yours': "Oops! It’s Not Mine!"}
    target = None
    affected = [p]
    if isinstance(options, dict):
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
    if kind in ('lucky', 'surprise') or kind.endswith('gain'):
        game['queue'][0:0] = [['draw', player, 2 if kind == 'surprise' else 1] for player in affected]
    elif kind == 'slow':
        game['actions'] = 1
        log(game, f'{name(game, p)} has one action this turn.')
    elif kind == 'extra_move':
        game['actions'] = ACTIONS + 1
        log(game, f'{name(game, p)} has {game["actions"]} moves this turn.')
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


def draw_prompt(game, player, count):
    if sum(map(len, game['piles'].values())) < count:
        return
    if len(hand(game, player)) == CAP:
        prompt(game, f'{name(game, player)}, return one skill first', [
            [card_label(game, card), ['make_room_random', player, count, card]]
            for card in hand(game, player)
        ], 'Your hand is full. Your new skill is still hidden.')
    else:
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
        ], 'Special Surprise!')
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
        if target == player:
            continue
        if hand(game, player):
            for card in person['hand']:
                options.append([f"{person['name']} · {card_label(game, card)}", ['request_skill', card]])
            if gifts and len(person['hand']) < CAP:
                options.append([f"Give a skill to {person['name']}", ['gift_target', target]])
    return options


def request_skill(game, card):
    player = game['active']
    target = next((p for p in order(game, range(len(game['players'])))
                   if p != player and card in hand(game, p)), None)
    require(target is not None and hand(game, player), 'Choose a skill another player has.')
    prompt(game, f'{name(game, player)}, what will you offer?', [
        [card_label(game, offer), ['consent', player, target, offer, card]]
        for offer in hand(game, player)
    ] + [['Cancel', ['skip']]], f'You want {card_label(game, card)} from {name(game, target)}.')


def trade_prompt(game, free=False):
    p = game['active']
    options = trade_options(game, p, not free)
    if options:
        prompt(game, f'{name(game, p)}, choose a skill', options + [['Cancel', ['skip']]],
               'Free swap' if free else 'Choose a skill from another player’s hand.')


def build_options(game, player):
    return [['Build with ' + ' + '.join(skill(game, card) for _, card in placements),
             ['build_do', key, placements]]
            for key in project_keys(game) for placements in build_sets(game, key, player)]


def build_sets(game, key, player, partner=None):
    field = key.split('|')[0]
    people = [player] if partner is None else [player, partner]
    card_owner = {card: p for p in people for card in hand(game, p)}
    eligible = [
        list({(owner, skill(game, card)): card for card, owner in reversed(list(card_owner.items()))
              if fits(game, field, i, card)}.values())
        if i >= 2 else [card for card in card_owner if fits(game, field, i, card)]
        for i in (0, 2, 3)
    ]
    seen = set()
    for pair, money, management in product(combinations(eligible[0], 2), eligible[1], eligible[2]):
        cards = [*pair, money, management]
        if {card_owner[card] for card in cards} != set(people):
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
    return f'{name(game, player)}: {", ".join(contributed)} ({len(contributed)} ★)'


def requirements(field):
    return [f'Any {field} skill', f'Any {field} skill', *GENERAL_TYPES]


def project_keys(game):
    for field in game['fields']:
        for number in range(1, GAME_LENGTHS[game.get('game_length', 'short')] + 1):
            key = f'{field}|{number}'
            if number == 2 and not all(game['projects'].get(f'{field}|1', [None])):
                continue
            if key not in game['projects']:
                yield key


def build_requirements(game, key):
    field = key.split('|')[0]
    cards = hand(game, game['active'])
    rows = []
    for label, indices in [(f'2 {field} skills', (0, 1)),
                           (GENERAL_TYPES[0], (2,)), (GENERAL_TYPES[1], (3,))]:
        matching = [skill(game, card) for card in cards if fits(game, field, indices[0], card)]
        rows.append(dict(label=label, matching=matching, needed=max(0, len(indices) - len(matching))))
    return rows


def fits(game, field, index, card):
    info = game['cards'][card]
    if index < 2:
        return info['pile'] == field
    return info['pile'] == GENERAL and info['skill'] == GENERAL_TYPES[index - 2]


def finish_if_complete(game):
    target = GAME_LENGTHS[game.get('game_length', 'short')]
    finished = Counter(key.split('|')[0] for key, slots in game['projects'].items() if all(slots))
    if all(finished[field] >= target for field in game['fields']):
        game['phase'] = 'finished'
        game['finished_at'] = time()
        log(game, 'All required projects are finished!', 'stars')


def apply_option(game, option):
    action, *args = option
    if action == 'skip':
        return
    if action == 'request_skill':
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
        key, placements, partner = args
        cards = [card for _, card in placements]
        label = ' · '.join(contribution_label(game, cards, p) for p in (game['active'], partner))
        prompt(game, f'{name(game, partner)}, build {project_name(key)} together?',
               [['Accept', ['build_do', *args]], ['Decline', ['build_decline', key, partner]]], label)
    elif action == 'build_decline':
        key, partner = args
        log(game, f'{name(game, partner)} declined to build {project_name(key)} together.')
    elif action == 'build_list':
        show_build_list(game)
    elif action == 'make_room_random':
        player, count, card = args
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
        spend(game)
    elif action == 'consent':
        player, target, card, other = args
        offer = f'{name(game, player)} offers {skill(game, card)}'
        if other is not None:
            offer += f' for {skill(game, other)}'
        spend(game)
        if game['phase'] == 'actions':
            offer += ' · This offer uses one move.'
        prompt(game, f'{name(game, target)}, do you accept?', [
            ['Accept', ['trade_do', *args]], ['Decline', ['trade_decline', target]]
        ], offer)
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
        key, placements, *partners = args
        player = game['active']
        field = key.split('|')[0]
        cards = [card for _, card in placements]
        people = [player, *partners]
        contributors = {card: p for p in people for card in hand(game, p)}
        require(game['phase'] == 'actions' and game['actions'] > 0 and key in project_keys(game)
                and len(partners) <= 1 and player not in partners
                and [i for i, _ in placements] == list(range(PROJECT_SIZE))
                and len(set(cards)) == PROJECT_SIZE
                and all(card in contributors and fits(game, field, i, card) for i, card in placements)
                and {contributors[card] for card in cards} == set(people),
                'A project needs all four matching skills before it can be built.')
        for card in cards:
            hand(game, contributors[card]).remove(card)
        game['projects'][key] = [dict(card=card, contributor=contributors[card], owner=contributors[card])
                                 for card in cards]
        builders = ' and '.join(name(game, p) for p in people)
        log(game, f'{builders} built {project_name(key)} with '
            + ' + '.join(skill(game, card) for card in cards), 'project')
        if partners:
            log(game, f'{builders} built {project_name(key)} together.', 'shared')
        spend(game)
        finish_if_complete(game)


def spend(game):
    if game['phase'] == 'actions':
        game['actions'] -= 1


def resolve_square(game, square):
    p = game['active']
    if square == 'Get a Skill':
        draw_prompt(game, p, 1)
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
            prompt(game, f'{name(game, p)}, change plans?', options + [['Skip', ['skip']]])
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
    game.update(die=die, phase='dice', actions=ACTIONS, switched=False)
    game['queue'].append(['move'])


def move_after_roll(game):
    p = game['active']
    person = game['players'][p]
    die = game['die']
    origin = person['position']
    destination = origin + die
    person['position'] = destination % 36
    game['movement'] = [position % 36 for position in range(origin, destination + 1)]
    square = BOARD[person['position']]
    log(game, f'{name(game, p)} rolled {die} and landed on {square}.', 'roll')
    if destination >= 36:
        log(game, f'{name(game, p)} passed START and earned a skill.')
        game['queue'].append(['draw', p, 1])
    game['queue'].extend([['square', square], ['actions']])


def controls(game):
    keys = ('roll', 'draw', 'build', 'trade')
    if game['phase'] == 'finished':
        return dict.fromkeys(keys, 'The game is finished.')
    if game['prompt']:
        return dict.fromkeys(keys, 'Finish the choice first.')
    if game['phase'] == 'roll':
        return dict(roll='', draw='Roll first.', build='Roll first.', trade='Roll first.')
    if game['phase'] != 'actions':
        return dict.fromkeys(keys, 'Finish the board square first.')
    p = game['active']
    result = dict(roll='You already rolled.')
    legal = {
        'draw': (any(game['piles'].values()), 'All piles are empty.'),
        'build': (any(project_keys(game)), 'All projects are built.'),
        'trade': (trade_options(game, p, True), 'No trade is available.'),
    }
    for action, (available, message) in legal.items():
        result[action] = 'No actions left.' if not game['actions'] else ('' if available else message)
    return result


def command(game, action, index=None, card=None):
    if action == 'dice_continue':
        require(game['phase'] == 'dice')
        game['phase'] = 'landing'
    elif action == 'request_skill':
        reason = controls(game)['trade']
        require(not reason, reason)
        request_skill(game, card)
    elif action == 'choose':
        require(game['prompt'] is not None)
        options = game['prompt']['options']
        require(index is not None and 0 <= index < len(options))
        option = options[index][1]
        game['prompt'] = None
        apply_option(game, option)
    else:
        available = controls(game)
        require(action in available and not available[action], available.get(action, 'Unknown action.'))
        p = game['active']
        if action == 'roll':
            roll(game)
            return
        elif action == 'draw':
            draw_prompt(game, p, 1)
            spend(game)
        elif action == 'build':
            show_build_list(game)
        elif action == 'trade':
            trade_prompt(game)
    advance(game)
    advance_turn_if_needed(game)


def advance_turn_if_needed(game):
    if game['phase'] == 'actions' and not game['prompt']:
        available = controls(game)
        player = game['active']
        no_moves = (game['actions'] > 0 and available['draw'] and available['trade']
                    and not build_options(game, player)
                    and not any(build_partners(game, key, player) for key in project_keys(game)))
        if no_moves or not game['actions']:
            if no_moves:
                game['metrics']['no_moves'] = game['metrics'].get('no_moves', 0) + 1
            next_player = (game['active'] + 1) % len(game['players'])
            game.update(active=next_player, turn=game['turn'] + 1,
                        round=game['round'] + int(next_player == game['first']),
                        phase='roll', actions=0, die=None, movement=[], switched=True)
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
    ceilings = [max(1, *column) for column in zip(*raw)]
    assignment = () if len(raw) == 1 else max(
        permutations(range(len(AWARDS)), len(raw)),
        key=lambda ordering: sum(Fraction(raw[p][a], ceilings[a]) for p, a in enumerate(ordering))
    )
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
        results.append(dict(name=name(game, p), award=AWARDS[assignment[p]] if assignment else 'Project champion',
                            scores=values, projects=projects))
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
    located = [card for cards in game['piles'].values() for card in cards]
    for p in range(len(game['players'])):
        assert len(hand(game, p)) <= CAP
        located.extend(hand(game, p))
    for key, slots in game['projects'].items():
        field = key.split('|')[0]
        assert len(slots) == PROJECT_SIZE
        for i, slot in enumerate(slots):
            if slot:
                card = slot['card']
                assert fits(game, field, i, card)
                assert all(0 <= slot[attr] < len(game['players']) for attr in ('owner', 'contributor'))
                located.append(card)
    if game['prompt']:
        option = game['prompt']['options'][0][1]
        if option[0] == 'keep':
            located.extend(option[2:])
    assert sorted(located) == sorted(game['cards'])
    event_ids = game['deck'] + game['discard'] + ([game['event']['id']] if game['event'] else [])
    assert sorted(event_ids) == list(range(len(EVENTS)))
